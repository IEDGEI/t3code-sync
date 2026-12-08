"""Import and refresh settled Codex chats in matching T3 projects before launch.

Python 3.9+ and Node.js 22.13+; no third-party packages.
Codex storage is always read-only. Events and projections are committed together.
"""
import argparse
import bisect
import contextlib
import ctypes
import datetime as dt
import hashlib
import json
import ntpath
import os
from pathlib import Path
import posixpath
import shutil
import sqlite3
import subprocess
import sys
from typing import Any, Dict, List, Optional
from transcripts import TranscriptError as SyncError, scan as scan_transcript, verify_guard

VERSION = "1.6.0"
SUPPORTED_MIGRATION = 81
SCHEMA_TABLES = (
    "orchestration_events", "orchestration_v2_projection_threads",
    "orchestration_v2_projection_messages", "orchestration_v2_projection_turn_items",
    "orchestration_v2_projection_runs", "orchestration_v2_projection_metadata",
    "orchestration_v2_turn_item_positions",
    "projection_projects", "orchestration_v2_projection_provider_threads", "provider_session_runtime",
)
# Filled from, and verified against, the installed T3 0.1.9 database.
SUPPORTED_SCHEMA = "0adb585032548396648a76542b93c8415ce075fbe9063be34948ffe4f04f5c50"
# T3 0.1.14 adds derived timeline counts. Pin their triggers and the search
# triggers too: accepting only the new table columns would miss broken indexes.
LATEST_TABLES = SCHEMA_TABLES + (
    "orchestration_v2_projection_turn_item_counts",
    "orchestration_v2_projection_thread_item_counts",
    "orchestration_v2_message_search",
)
LATEST_TRIGGERS = tuple("orchestration_v2_" + name for name in (
    "message_search_delete", "message_search_insert", "message_search_thread_exclude",
    "message_search_thread_include", "message_search_update",
    "thread_item_counts_count_delete", "thread_item_counts_count_insert",
    "thread_item_counts_count_update", "thread_item_counts_run_delete", "thread_item_counts_run_insert",
    "turn_item_counts_delete", "turn_item_counts_insert", "turn_item_counts_update",
))
LATEST_SCHEMA = "5305e6de353d3559c09770d725a75ab0af696bd03d8308ae98c25920b1a33818"
PREFIX = "codex-autosync:v1:"
MAX_BATCH_MESSAGES = 500
INITIAL_HISTORY_MESSAGES = 200


class ClosingConnection(sqlite3.Connection):
    """Commit/rollback like sqlite3's context manager, then release the handle."""
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def json_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def readonly(path: Path) -> sqlite3.Connection:
    # Path.as_uri quotes Korean names, spaces, '#' and '?' safely.
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5,
                         factory=ClosingConnection)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA query_only=ON")
    return db


def schema_digest(db: sqlite3.Connection, tables=SCHEMA_TABLES, triggers=()) -> str:
    definitions = []
    for kind, names in (("table", tables), ("trigger", triggers)):
        for name in names:
            row = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", (kind, name)).fetchone()
            if row is None:
                raise SyncError("Required T3 " + kind + " is missing: " + name)
            definitions.append([name, row[0]])
    return hashlib.sha256(json_text(definitions).encode()).hexdigest()


def verify_schema(db: sqlite3.Connection) -> dict:
    migration = db.execute("SELECT MAX(migration_id) FROM effect_sql_migrations").fetchone()[0]
    if migration == SUPPORTED_MIGRATION:
        tables, triggers, expected = SCHEMA_TABLES, (), SUPPORTED_SCHEMA
    elif migration == 130:
        tables, triggers, expected = LATEST_TABLES, LATEST_TRIGGERS, LATEST_SCHEMA
    else:
        raise SyncError("Unsupported T3 database migration %s; supported: 81 (0.1.9), 130 (0.1.14). No changes were made." % migration)
    if schema_digest(db, tables, triggers) != expected:
        raise SyncError("Unsupported T3 database schema at migration %s; no changes were made." % migration)
    return dict(migration=migration, schema=expected, tables=tables, triggers=triggers)


def snapshot_token(db: sqlite3.Connection) -> str:
    digest = hashlib.sha256()
    for query in (
        "SELECT COALESCE(MAX(sequence),0),COUNT(*) FROM orchestration_events",
        "SELECT * FROM orchestration_v2_projection_metadata ORDER BY projection_name",
        "SELECT thread_id,payload_json FROM orchestration_v2_projection_threads ORDER BY thread_id",
        "SELECT message_id,payload_json FROM orchestration_v2_projection_messages ORDER BY message_id",
        "SELECT project_id,title,workspace_root,deleted_at,archived_at FROM projection_projects ORDER BY project_id",
        "SELECT provider_thread_id,payload_json FROM orchestration_v2_projection_provider_threads ORDER BY provider_thread_id",
        "SELECT thread_id,runtime_payload_json FROM provider_session_runtime ORDER BY thread_id",
        "SELECT run_id,status,payload_json FROM orchestration_v2_projection_runs ORDER BY run_id",
        "SELECT thread_id,turn_item_id,ordinal FROM orchestration_v2_turn_item_positions ORDER BY thread_id,turn_item_id",
    ):
        for row in db.execute(query):
            digest.update(json_text(list(row)).encode())
            digest.update(b"\n")
    return digest.hexdigest()


def _windows_processes():
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                    ("pid", wintypes.DWORD), ("heap", ctypes.c_size_t),
                    ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                    ("parent", wintypes.DWORD), ("priority", wintypes.LONG),
                    ("flags", wintypes.DWORD), ("exe", wintypes.WCHAR * 260)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
    kernel.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.CreateToolhelp32Snapshot(2, 0)
    if handle == ctypes.c_void_p(-1).value:
        raise SyncError("Cannot inspect running processes; refusing to write.")
    entry = Entry()
    entry.dwSize = ctypes.sizeof(entry)
    try:
        more = kernel.Process32FirstW(handle, ctypes.byref(entry))
        if not more:
            raise SyncError("Process inventory is unavailable; refusing to write.")
        while more:
            yield int(entry.pid), entry.exe
            more = kernel.Process32NextW(handle, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(handle)


def _linux_running(home: Path, exe: Path, proc: Path = Path('/proc')) -> bool:
    """Inspect same-user processes and the recorded server; never send signals."""
    runtime = home / 'userdata' / 'server-runtime.json'
    runtime_pid = None
    try:
        data = json.loads(runtime.read_text(encoding='utf-8'))
        runtime_pid = data['pid']
        if type(runtime_pid) is not int or runtime_pid <= 0:
            raise ValueError('invalid pid')
    except FileNotFoundError:
        pass
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SyncError('Cannot verify T3 runtime ownership; refusing to write.') from exc
    target = str(exe.resolve())
    database = str((home / 'userdata' / 'statev2.sqlite').resolve())
    db_files = {database, database + '-wal', database + '-shm'}
    try:
        entries = list(proc.iterdir())
        if not (proc / str(os.getpid())).is_dir():
            raise OSError('process inventory unavailable')
        for entry in entries:
            if not entry.name.isdigit() or int(entry.name) == os.getpid():
                continue
            try:
                if entry.stat().st_uid != os.getuid() and int(entry.name) != runtime_pid:
                    continue
                # Zombies retain a PID but no longer access the database.
                stat_fields = (entry / 'stat').read_text().rsplit(')', 1)[1].split()
                if stat_fields[0] == 'Z':
                    continue
                args = [os.fsdecode(arg) for arg in (entry / 'cmdline').read_bytes().split(b'\0') if arg]
                # These non-dumpable OS managers do not open T3 databases. Their
                # child services remain in the inventory and are checked normally.
                if args == ['(sd-pam)'] or (args and args[0] in ('/usr/lib/systemd/systemd', '/lib/systemd/systemd') and '--user' in args):
                    continue
                executable = os.readlink(entry / 'exe').removesuffix(' (deleted)')
                # Our SQLite transaction worker is expected to hold this DB open.
                if int(stat_fields[1]) == os.getpid() and args[1:] == [str(Path(__file__).with_name('writer.cjs')), database]:
                    continue
                if executable == target or (args and args[0] == target):
                    return True
                name = Path(executable).name.lower()
                if name in ('t3', 't3code', 't3-code', 't3 code', 't3 code (beta)'):
                    return True
                # This also catches user services and custom server wrappers.
                for descriptor in (entry / 'fd').iterdir():
                    try:
                        if os.readlink(descriptor).removesuffix(' (deleted)') in db_files:
                            return True
                    except FileNotFoundError:
                        continue
                environment = dict(item.split(b'=', 1) for item in
                    (entry / 'environ').read_bytes().split(b'\0') if b'=' in item)
                appimage = environment.get(b'APPIMAGE')
                if appimage and str(Path(os.fsdecode(appimage)).resolve()) == target:
                    return True
                if name in ('node', 'bun', 'electron'):
                    if environment.get(b'T3CODE_HOME') == os.fsencode(str(home.resolve())):
                        return True
                    if any('server.asar/' in arg and 't3' in arg.lower() for arg in args[1:]):
                        return True
                    if int(entry.name) == runtime_pid:
                        # A reused generic runtime PID cannot prove server ownership.
                        raise SyncError('Recorded server PID has an ambiguous runtime; refusing to write.')
            except (FileNotFoundError, ProcessLookupError):
                # A process may exit between enumeration and inspection.
                continue
    except (OSError, ValueError, IndexError) as exc:
        raise SyncError('Cannot inspect Linux processes; refusing to write.') from exc
    return False


def t3_running(home: Path, exe: Path) -> bool:
    if os.name == "nt":
        processes = dict(_windows_processes())
        if not any(name.casefold() == "explorer.exe" for name in processes.values()):
            raise SyncError("Desktop process inventory is restricted; refusing to write.")
        if any(name.casefold() == exe.name.casefold() for name in processes.values()):
            return True
        runtime = home / "userdata" / "server-runtime.json"
        if runtime.exists():
            try:
                pid = json.loads(runtime.read_text(encoding="utf-8"))["pid"]
                # A stale pid reused by an unrelated process is not a T3 server.
                name = processes.get(pid, "").casefold()
                if name in ("node.exe", "bun.exe", "t3.exe", exe.name.casefold()):
                    return True
            except (ValueError, KeyError, TypeError):
                raise SyncError("Cannot verify T3 runtime ownership; refusing to write.")
        return False
    if sys.platform == 'linux':
        return _linux_running(home, exe)
    if sys.platform == 'darwin':
        from macos import running
        return running(home, exe, SyncError)
    raise SyncError("Automatic process detection requires Windows, Linux or macOS.")


@contextlib.contextmanager
def launch_lock(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("a+b")
    handle.seek(0)
    if not handle.read(1):
        handle.write(b"0")
        handle.flush()
    handle.seek(0)
    try:
        if os.name == "nt":
            import msvcrt
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise SyncError("Another auto-sync launcher is already running.") from exc
        else:
            import fcntl
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise SyncError("Another auto-sync launcher is already running.") from exc
        yield
    finally:
        # Closing releases the lock, including on exceptions.
        handle.close()


def content_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if not isinstance(content, list):
        return ""
    return "\n".join(part["text"].strip() for part in content
                     if isinstance(part, dict) and isinstance(part.get("text"), str)
                     and part["text"].strip())


def hidden_user(payload: Dict[str, Any]) -> bool:
    meta = payload.get("internal_chat_message_metadata_passthrough")
    if not isinstance(meta, dict):
        return False
    kinds = meta.get("content_item_kinds")
    if isinstance(kinds, list) and kinds:
        # Preserve actual user text and user responses, excluding harness/AGENTS envelopes.
        return not any(isinstance(kind, str) and kind.startswith("user.") for kind in kinds)
    return False


def source_identity(path: Path):
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns


def read_records(path: Path, byte_limit: Optional[int] = None) -> List[Dict[str, Any]]:
    return scan_transcript(path, byte_limit)[0]


def transcript_records(native_id: str, path: Path, paths: Dict[str, Path],
                       visited=None, byte_limit=None, cache_dir=None, writable=False, diagnostics=None):
    visited = set() if visited is None else set(visited)
    if native_id in visited or len(visited) >= 16:
        raise SyncError("Cyclic or excessively deep inherited Codex history.")
    visited.add(native_id)
    records, source_guard, stats = scan_transcript(path, byte_limit, cache_dir, writable)
    if diagnostics is not None:
        diagnostics.append(stats)
    guards = {str(path): source_guard}
    meta = next((r.get("payload", {}) for r in records if r.get("type") == "session_meta"), {})
    if meta.get("id", meta.get("session_id")) != native_id:
        raise SyncError("Source transcript identity differs from the imported chat.")
    base = meta.get("history_base")
    if base:
        parent_id = base.get("thread_id")
        end = base.get("end_byte_offset")
        if parent_id not in paths or not isinstance(end, int) or end < 0:
            raise SyncError("Inherited Codex history is unavailable.")
        inherited, inherited_guards = transcript_records(parent_id, paths[parent_id], paths, visited, end,
                                                        cache_dir, writable, diagnostics)
        guards.update(inherited_guards)
        records = [r for r in inherited if r.get("type") != "session_meta"] + records
    return records, guards


def parse_messages(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Mirror T3's deduplication, retaining all history for alignment, not just 200 items."""
    # Ignore the unfinished tail. Never import the latest still-running user turn.
    terminals = [i for i, r in enumerate(records) if r.get("type") == "event_msg"
                 and r.get("payload", {}).get("type") in ("task_complete", "turn_aborted")]
    if not terminals:
        raise SyncError("No settled Codex turn found; deferred.")
    records = records[:terminals[-1] + 1]
    skip = set()
    canonical = set()
    response_users = []

    def finish_turn():
        matching = {turn for _, turn, text in response_users if text in canonical}
        skip.update(index for index, turn, _ in response_users if turn in matching)
        canonical.clear()
        response_users.clear()

    for index, record in enumerate(records):
        payload = record.get("payload") or {}
        if record.get("type") == "response_item" and payload.get("type") == "message":
            if payload.get("role") == "assistant":
                finish_turn()
            elif payload.get("role") == "user":
                metadata = payload.get("internal_chat_message_metadata_passthrough") or {}
                turn = metadata.get("turn_id") if isinstance(metadata, dict) else None
                text = content_text(payload.get("content"))
                if turn and text:
                    response_users.append((index, turn, text))
        elif record.get("type") == "event_msg" and payload.get("type") == "user_message":
            canonical.add((payload.get("message") or "").strip())
    finish_turn()
    messages = []
    occurrences = {}
    active_turn = None
    for index, record in enumerate(records):
        payload = record.get("payload") or {}
        if record.get('type') == 'event_msg' and payload.get('type') == 'task_started':
            active_turn = payload.get('turn_id')
        elif record.get('type') == 'event_msg' and payload.get('type') in ('task_complete', 'turn_aborted'):
            active_turn = None
        metadata = payload.get('internal_chat_message_metadata_passthrough') or {}
        turn_id = metadata.get('turn_id') if isinstance(metadata, dict) else None
        turn_id = turn_id or payload.get('turn_id') or active_turn
        canonical_user = record.get("type") == "event_msg" and payload.get("type") == "user_message"
        response = record.get("type") == "response_item" and payload.get("type") == "message"
        if not canonical_user and not response:
            continue
        role = "user" if canonical_user else payload.get("role")
        text = payload.get("message", "") if canonical_user else content_text(payload.get("content"))
        if role not in ("user", "assistant") or not isinstance(text, str) or not text.strip():
            continue
        if canonical_user:
            for previous in reversed(messages):
                if previous["role"] == "assistant":
                    break
                if previous["response_user"] and previous["text"].strip() == text.strip():
                    messages.remove(previous)
                    break
        elif role == "user":
            if index in skip:
                continue
            duplicate = False
            for previous in reversed(messages):
                if previous["role"] == "assistant":
                    break
                if not previous["response_user"] and previous["text"].strip() == text.strip():
                    duplicate = True
                    break
            if duplicate:
                continue
        timestamp = record.get("timestamp")
        if not isinstance(timestamp, str):
            raise SyncError("A source message has no timestamp.")
        try:
            dt.datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except ValueError as exc:
            raise SyncError("Invalid source message timestamp.") from exc
        identity = (payload.get("id"), role, timestamp, text)
        occurrence = occurrences.get(identity, 0)
        occurrences[identity] = occurrence + 1
        messages.append({"role": role, "text": text, "createdAt": timestamp,
                         "sourceId": payload.get("id"), "hidden": role == "user" and hidden_user(payload),
                         "occurrence": occurrence, "response_user": not canonical_user and role == "user",
                         "turnId": turn_id})
    return messages


def message_key(message):
    return message["role"], message["text"].strip()


def at_millisecond(value):
    try:
        stamp = dt.datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(dt.timezone.utc)
        return stamp.replace(microsecond=(stamp.microsecond // 1000) * 1000)
    except ValueError:
        return value


def appended_messages(existing, source):
    if not existing:
        raise SyncError("Imported chat has no baseline messages; left unchanged.")
    positions = {}
    for index, message in enumerate(source):
        positions.setdefault(message_key(message), []).append(index)
    cursor = -1
    for message in existing:
        choices = positions.get(message_key(message), [])
        start = bisect.bisect_right(choices, cursor)
        candidates = choices[start:]
        # Exact timestamps distinguish repeated short replies; do not guess a branch.
        # Native T3 EventSink stores UTC milliseconds. Codex can emit the same
        # instant without a fraction (or with microseconds); compare the wire
        # precision so a second live batch recognizes the first one.
        exact = [i for i in candidates if at_millisecond(source[i]["createdAt"]) == at_millisecond(message["createdAt"])]
        if not exact:
            raise SyncError("Existing T3 history is not an unchanged source subsequence; left unchanged.")
        cursor = exact[0]
    return [message for message in source[cursor + 1:] if not message.get("hidden", False)]


def continuation_messages(db, thread, native_id, existing, source):
    """Append only after proving T3's settled native turns belong to this source.

    Native timestamps are receipt times, so use strong turn/item identities.
    Never rewrite T3's messages, runs, tools, provider state or Codex storage.
    """
    def refuse(reason):
        raise SyncError('Chat was continued inside T3; ' + reason + '; left unchanged.')

    tid = thread['id']
    lineage = thread.get('lineage') or {}
    if (thread.get('providerInstanceId') != 'codex'
            or thread.get('modelSelection', {}).get('instanceId') != 'codex'
            or any(thread.get(k) for k in ('forkedFrom', 'delegatedFrom', 'handoff'))
            or any(lineage.get(k) for k in ('parentThreadId', 'relationshipToParent', 'sideChat', 'workflowStep'))):
        refuse('provider or lineage is not a shared root Codex chat')
    providers = [json.loads(r[0]) for r in db.execute(
        'SELECT payload_json FROM orchestration_v2_projection_provider_threads WHERE thread_id=?', (tid,))]
    roots = [p for p in providers if p.get('ownerNodeId') is None]
    if len(roots) != 1:
        refuse('native provider ownership is ambiguous')
    provider = roots[0]
    ref = provider.get('nativeThreadRef') or {}
    if (provider.get('id') != thread.get('activeProviderThreadId') or provider.get('appThreadId') != tid
            or provider.get('driver') != 'codex' or provider.get('providerInstanceId') != 'codex'
            or ref != dict(driver='codex', nativeId=native_id, strength='strong')
            or provider.get('status') not in ('idle', 'not_loaded') or provider.get('forkedFrom')
            or provider.get('pendingBackgroundTasks') or provider.get('handoffIds')):
        refuse('native provider is busy, forked or points to another session')
    run_values = [json.loads(row[0]) for row in db.execute(
        'SELECT payload_json FROM orchestration_v2_projection_runs WHERE thread_id=?', (tid,))]
    if any(not r.get('id') for r in run_values):
        refuse('native run identities are missing')
    runs = {r['id']: r for r in run_values}
    if not runs or any(r.get('status') != 'completed' or r.get('providerThreadId') != provider['id']
                       or r.get('providerInstanceId') != 'codex' for r in runs.values()):
        refuse('native runs are unfinished or their ownership cannot be verified')
    # Read the canonical events rather than relying on extra, unpinned projection tables.
    attempts, turns = {}, {}
    for row in db.execute("SELECT event_type,payload_json FROM orchestration_events WHERE stream_id=? "
                          "AND event_type IN ('run-attempt.updated','provider-turn.updated') ORDER BY sequence", (tid,)):
        value = json.loads(row[1])
        (attempts if row[0] == 'run-attempt.updated' else turns)[value['id']] = value
    run_turns = {rid: set() for rid in runs}
    for turn in turns.values():
        if turn.get('providerThreadId') != provider['id']:
            continue  # Child-agent turns remain in T3; they are not root transcript messages.
        attempt = attempts.get(turn.get('runAttemptId'), {})
        ref = turn.get('nativeTurnRef') or {}
        rid = attempt.get('runId')
        if (rid not in runs or attempt.get('nativeThreadId') != native_id
                or attempt.get('providerThreadId') != provider['id']
                or turn.get('status') != 'completed' or ref.get('driver') != 'codex'
                or ref.get('strength') != 'strong' or not ref.get('nativeId')):
            refuse('native turn identity or completion cannot be verified')
        run_turns[rid].add(ref['nativeId'])
    if any(not ids for ids in run_turns.values()):
        refuse('native turn identities are missing')
    if len(set().union(*run_turns.values())) != sum(map(len, run_turns.values())):
        refuse('multiple runs claim the same native turn')
    items = [json.loads(row[0]) for row in db.execute(
        'SELECT payload_json FROM orchestration_v2_projection_turn_items WHERE thread_id=?', (tid,))]
    message_items = {}
    for item in items:
        if item.get('messageId'):
            if item['messageId'] in message_items:
                refuse('a message has ambiguous timeline ownership')
            message_items[item['messageId']] = item
    positions, cursor = {}, -1
    native_positions, baseline_positions = [], []
    by_key = {}
    for index, value in enumerate(source):
        by_key.setdefault(message_key(value), []).append(index)
    for message in existing:
        item = message_items.get(message['id'])
        if not item or message.get('streaming'):
            refuse('a message is streaming or has no timeline anchor')
        rid = message.get('runId')
        if rid and item.get('providerThreadId') != provider['id']:
            if any(p.get('id') == item.get('providerThreadId') and p.get('ownerNodeId') for p in providers):
                continue
            refuse('a native message belongs to another provider')
        candidates = []
        keys = [message_key(message)]
        prefix = "[T3 Code: this message came through T3 Code's tools, not from the user typing in this chat.]\n\n"
        if rid and message['role'] == 'user' and message.get('creationSource') == 'mcp':
            keys.append(('user', prefix + message['text'].strip()))
        for index in sorted({i for key in keys for i in by_key.get(key, []) if i > cursor}):
            value = source[index]
            if value.get('hidden') or value['role'] != message['role']:
                continue
            text = value['text'].strip()
            if rid:
                if rid not in runs or value.get('turnId') not in run_turns[rid]:
                    continue
                if message['role'] == 'assistant':
                    ref = item.get('nativeItemRef') or {}
                    if (ref.get('driver') != 'codex' or ref.get('strength') != 'strong'
                            or not ref.get('nativeId') or ref['nativeId'] != value.get('sourceId')):
                        continue
                elif message.get('creationSource') == 'mcp':
                    if text.startswith(prefix):
                        text = text[len(prefix):]
            elif (message.get('nodeId') is not None
                  or at_millisecond(message['createdAt']) != at_millisecond(value['createdAt'])):
                continue
            if text == message['text'].strip():
                candidates.append(index)
        if not candidates or (rid and len(candidates) != 1):
            refuse('native message content/identity differs or the source was rewritten')
        cursor = candidates[0]
        positions[cursor] = item['ordinal']
        (native_positions if rid else baseline_positions).append(cursor)
    if not native_positions:
        refuse('no native messages could be anchored')
    # Preserve the intentionally omitted initial history. Fill later gaps too,
    # e.g. a user resumed T3 before the previous Codex turn reached its UI.
    baseline = max((i for i in baseline_positions if i < min(native_positions)), default=-1)
    native_turn_ids = set().union(*run_turns.values())
    missing = [i for i, value in enumerate(source) if i > baseline and i not in positions and not value.get('hidden')]
    if any(source[i].get('turnId') in native_turn_ids for i in missing):
        refuse('the source native turn and T3 messages are not an exact match')
    occupied = {item['ordinal'] for item in items}
    planned = {}
    # Allocate before the next known message, preserving gaps between T3 runs.
    # Refuse tightly packed/rewritten timelines instead of moving native items.
    anchors = sorted(positions)
    if any(positions[left] >= positions[right] for left, right in zip(anchors, anchors[1:])):
        refuse('existing timeline order differs from the source')
    groups = {}
    for index in missing:
        groups.setdefault(bisect.bisect_right(anchors, index), []).append(index)
    for slot, indices in groups.items():
        if slot == len(anchors):
            start = max(occupied, default=0) + 1
            planned.update((index, start + offset) for offset, index in enumerate(indices))
            continue
        ordinal = positions[anchors[slot]] - 1
        previous = positions[anchors[slot-1]] if slot else -1
        for index in reversed(indices):
            while ordinal in occupied:
                ordinal -= 1
            if ordinal <= previous or ordinal < 0:
                refuse('no safe timeline position is available')
            planned[index] = ordinal
            ordinal -= 1
    return [dict(source[i], syncOrdinal=planned[i]) for i in missing]


def current_messages(db, thread_id, checkpoint):
    values = {row["message_id"]: json.loads(row["payload_json"]) for row in db.execute(
        "SELECT message_id,payload_json FROM orchestration_v2_projection_messages WHERE thread_id=?", (thread_id,))}
    order = {}
    for row in db.execute('SELECT ordinal,payload_json FROM orchestration_v2_projection_turn_items WHERE thread_id=?',(thread_id,)):
        item = json.loads(row['payload_json'])
        if item.get('messageId'):
            order[item['messageId']] = row['ordinal']
    for row in db.execute("SELECT payload_json FROM orchestration_events WHERE stream_id=? AND sequence>? "
                          "AND event_type='turn-item.updated' ORDER BY sequence",(thread_id,checkpoint)):
        item=json.loads(row[0])
        if item.get('messageId'):
            order[item['messageId']] = item['ordinal']
    for row in db.execute("SELECT payload_json FROM orchestration_events WHERE stream_id=? "
                          "AND application_event_version=2 AND event_type='message.updated' AND sequence>? "
                          "ORDER BY sequence", (thread_id, checkpoint)):
        payload = json.loads(row[0])
        values[payload["id"]] = payload
    return sorted(values.values(), key=lambda value: (value["createdAt"],order.get(value['id'],0),value["id"]))


def event_pair(thread_id, message, ordinal):
    signature = json_text([thread_id, message.get("sourceId"), message.get("occurrence", 0), message["role"],
                           message["createdAt"], message["text"]])
    token = hashlib.sha256(signature.encode()).hexdigest()[:32]
    message_id = PREFIX + "message:" + thread_id + ":" + token
    item_id = PREFIX + "item:" + thread_id + ":" + token
    at = message["createdAt"]
    user = message["role"] == "user"
    payload = {"createdBy": "user" if user else "agent", "creationSource": "server",
               "id": message_id, "threadId": thread_id, "runId": None, "nodeId": None,
               "role": message["role"], "text": message["text"], "attachments": [],
               "streaming": False, "createdAt": at, "updatedAt": at}
    item = {"id": item_id, "threadId": thread_id, "runId": None, "nodeId": None,
            "providerThreadId": None, "providerTurnId": None, "nativeItemRef": None,
            "parentItemId": None, "ordinal": ordinal, "status": "completed", "title": None,
            "startedAt": at, "completedAt": at, "updatedAt": at,
            "type": "user_message" if user else "assistant_message", "messageId": message_id,
            "text": message["text"]}
    if user:
        item.update(createdBy="user", creationSource="server", inputIntent="turn_start", attachments=[])
    else:
        item["streaming"] = False
    return [
        {"id": PREFIX + "event:" + message_id, "threadId": thread_id,
         "type": "message.updated", "occurredAt": at, "payload": payload},
        {"id": PREFIX + "event:" + item_id, "threadId": thread_id,
         "type": "turn-item.updated", "occurredAt": at, "payload": item},
    ]


def normalize_project_path(value):
    value = str(value or '')
    if not value:
        return ''
    # Preserve POSIX case and literal backslashes, even when testing on Windows.
    if value.startswith('/') and not value.startswith('//'):
        return posixpath.normpath(value)
    value = value.replace('/', '\\')
    if value.startswith('\\\\?\\UNC\\'):
        value = '\\\\' + value[8:]
    elif value.startswith('\\\\?\\'):
        value = value[4:]
    return ntpath.normpath(value).casefold().rstrip('\\')


class ProjectRoots(dict):
    registry = None
    identity = None


def read_sources(codex_home):
    wanted = ('id', 'rollout_path', 'cwd', 'name', 'title', 'archived', 'source',
              'thread_source', 'project_id', 'model')
    index_path = Path(codex_home) / 'state_5.sqlite'
    identity = index_path.stat()
    with readonly(index_path) as codex:
        codex.execute('BEGIN')
        columns = {row['name'] for row in codex.execute('PRAGMA table_info(threads)')}
        names = [name for name in wanted if name in columns]
        sources = {row['id']:dict(row) for row in codex.execute(
            'SELECT ' + ','.join(names) + ' FROM threads ORDER BY id')}
        roots = ProjectRoots()
        roots.identity = [normalize_project_path(str(index_path.resolve())), identity.st_dev, identity.st_ino]
        if codex.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='projects'").fetchone():
            roots.registry = sorted(row[0] for row in codex.execute('SELECT id FROM projects'))
        if codex.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='project_roots'").fetchone():
            for row in codex.execute('SELECT project_id,path FROM project_roots ORDER BY project_id,position'):
                if roots.registry is not None and row['project_id'] not in roots.registry:
                    raise SyncError('Codex project catalog is inconsistent; no changes were made.')
                roots.setdefault(row['project_id'], []).append(row['path'])
    user_sources = {key:value for key,value in sources.items() if user_source(value)}
    signature = hashlib.sha256(json_text([user_sources, roots, roots.registry, roots.identity]).encode()).hexdigest()
    return sources, roots, signature


def user_source(source):
    return (source.get('thread_source') in (None, 'user') and
            not str(source.get('source') or '').lstrip().startswith('{'))


def matching_project(source, projects, roots):
    if not user_source(source) or source.get('archived'):
        return None
    current = normalize_project_path(source.get('cwd'))
    matches = [p for p in projects if normalize_project_path(p['workspace_root']) == current]
    if not matches:
        candidates = {normalize_project_path(value) for value in roots.get(source.get('project_id'), [])}
        matches = [p for p in projects if normalize_project_path(p['workspace_root']) in candidates]
    if len(matches) > 1:
        raise SyncError('Current Codex project matches several T3 projects; left unchanged.')
    return matches[0] if matches else None


def metadata_event(thread):
    token = hashlib.sha256(json_text(thread).encode()).hexdigest()[:24]
    return {'id':PREFIX + 'thread:' + thread['id'] + ':' + token, 'threadId':thread['id'],
            'type':'thread.metadata-updated', 'occurredAt':thread['updatedAt'], 'payload':thread}


def verify_empty_import(db, thread, native):
    """Only seed a T3-created Codex link with no past or current native activity."""
    tid = thread['id']
    lineage = thread.get('lineage') or {}
    if (tid != 'import:codex:' + native or thread.get('providerInstanceId') != 'codex'
            or thread.get('archivedAt') or thread.get('deletedAt')
            or any(thread.get(k) for k in ('branch', 'worktreePath', 'forkedFrom', 'delegatedFrom', 'handoff'))
            or any(lineage.get(k) for k in ('parentThreadId', 'relationshipToParent', 'sideChat', 'workflowStep'))):
        raise SyncError('Empty chat has native or fork settings; left unchanged.')
    for table in ('orchestration_v2_projection_messages', 'orchestration_v2_projection_turn_items',
                  'orchestration_v2_projection_runs', 'orchestration_v2_turn_item_positions', 'provider_session_runtime'):
        if db.execute('SELECT 1 FROM ' + table + ' WHERE thread_id=? LIMIT 1', (tid,)).fetchone():
            raise SyncError('Chat without an imported baseline already has activity; left unchanged.')
    types = dict(db.execute('SELECT event_type,COUNT(*) FROM orchestration_events WHERE stream_id=? GROUP BY event_type', (tid,)))
    if (types.get('thread.created') != 1 or types.get('provider-thread.updated') != 1
            or set(types) - {'thread.created', 'provider-thread.updated', 'thread.visit-recorded', 'thread.visited'}):
        raise SyncError('Empty chat has prior native events; left unchanged.')
    providers = db.execute('SELECT provider_thread_id,payload_json FROM orchestration_v2_projection_provider_threads WHERE thread_id=?', (tid,)).fetchall()
    if len(providers) != 1:
        raise SyncError('Empty chat has ambiguous provider ownership; left unchanged.')
    provider = json.loads(providers[0]['payload_json'])
    reference = provider.get('nativeThreadRef') or {}
    if (providers[0]['provider_thread_id'] != thread.get('activeProviderThreadId')
            or provider.get('appThreadId') != tid or provider.get('driver') != 'codex'
            or provider.get('providerInstanceId') != 'codex' or reference.get('driver') != 'codex'
            or reference.get('nativeId') != native or reference.get('strength') != 'strong'
            or provider.get('status') not in ('not_loaded', 'idle')
            or any(provider.get(k) is not None for k in ('ownerNodeId', 'firstRunOrdinal', 'lastRunOrdinal'))
            or provider.get('pendingBackgroundTasks') or provider.get('handoffIds')):
        raise SyncError('Empty chat provider is active or does not match its Codex source; left unchanged.')


def history_events(thread_id, messages, omitted):
    created = messages[0]['createdAt']
    events = []
    if omitted:
        notice = dict(id=PREFIX+'history:'+thread_id, threadId=thread_id, runId=None, nodeId=None,
                      providerThreadId=None, providerTurnId=None, nativeItemRef=None, parentItemId=None,
                      ordinal=0, status='completed', title=None, startedAt=created, completedAt=created,
                      updatedAt=created, type='system_notice',
                      message=str(omitted)+' earlier messages were not imported. This chat keeps the first '
                      'message and recent history. The original Codex transcript is unchanged.')
        events.append({'id':PREFIX+'notice:'+thread_id, 'threadId':thread_id, 'type':'turn-item.updated',
                       'occurredAt':created, 'payload':notice})
    for ordinal, message in enumerate(messages, 1):
        events.extend(event_pair(thread_id, message, ordinal))
    return events


def initial_thread_events(source, project, messages, omitted):
    native = source['id']
    thread_id = 'import:codex:' + native
    provider_id = 'provider-thread:provider:codex:provider-instance:codex:native-thread:' + native
    created, updated = messages[0]['createdAt'], messages[-1]['createdAt']
    model = source.get('model')
    if not model and project.get('default_model_selection_json'):
        selection = json.loads(project['default_model_selection_json'])
        if selection.get('instanceId') == 'codex':
            model = selection.get('model')
    title = source.get('name') or source.get('title') or 'Imported Codex chat'
    title = title.strip().split('\n')[0][:150] or 'Imported Codex chat'
    thread = dict(createdBy='system', creationSource='server', id=thread_id,
                  projectId=project['project_id'], title=title, providerInstanceId='codex',
                  modelSelection={'instanceId':'codex', 'model':model or 'gpt-6.1-sol'},
                  runtimeMode='full-access', interactionMode='default', branch=None, worktreePath=None,
                  linkedPullRequest=None, branchPullRequest=None, activeProviderThreadId=provider_id,
                  historyOrigin='v1_import', lineage={'parentThreadId':None,'relationshipToParent':None,
                                                    'rootThreadId':thread_id}, forkedFrom=None,
                  createdAt=created, updatedAt=updated, archivedAt=None, settledOverride='settled',
                  settledAt=updated, unsettledAt=None, snoozedUntil=None, snoozedAt=None,
                  pinnedAt=None, pinOrderKey=None, activeOrderKey=None, lastVisitedAt=None, deletedAt=None)
    provider = dict(id=provider_id, driver='codex', providerInstanceId='codex', providerSessionId=None,
                    appThreadId=thread_id, ownerNodeId=None,
                    nativeThreadRef={'driver':'codex','nativeId':native,'strength':'strong'},
                    nativeConversationHeadRef=None, status='idle', firstRunOrdinal=None, lastRunOrdinal=None,
                    handoffIds=[], forkedFrom=None, pendingBackgroundTasks=[], createdAt=created, updatedAt=updated)
    events = [{'id':PREFIX+'created:'+thread_id, 'threadId':thread_id, 'type':'thread.created',
               'occurredAt':created, 'payload':thread}]
    events.extend(history_events(thread_id, messages, omitted))
    events.append({'id':PREFIX+'provider:'+thread_id, 'threadId':thread_id, 'type':'provider-thread.updated',
                   'occurredAt':updated, 'payload':provider})
    return events, title


def allocate_messages(sizes, budget):
    """Share the batch across ready chats, then reuse unused shares."""
    allocated = [0] * len(sizes)
    pending = [i for i, size in enumerate(sizes) if size > 0]
    while budget > 0 and pending:
        share = max(1, budget // len(pending))
        remaining = []
        for i in pending:
            take = min(sizes[i] - allocated[i], share, budget)
            allocated[i] += take
            budget -= take
            if allocated[i] < sizes[i]:
                remaining.append(i)
        pending = remaining
    return allocated


def load_archive_state(path):
    try:
        state = json.loads(Path(path).read_text(encoding='utf-8'))
        if (state.get('version') != 1 or not isinstance(state.get('knownSources'), list)
                or not isinstance(state.get('projectBindings'), dict)):
            raise ValueError('Invalid archive state')
        identity = state.get('identity')
        if (not isinstance(identity, list) or len(identity) != 3
                or not isinstance(identity[0], str) or not all(type(v) is int for v in identity[1:])
                or not all(isinstance(v, str) for v in state['knownSources'])):
            raise ValueError('Invalid archive identity')
        for binding in state['projectBindings'].values():
            if (not isinstance(binding, dict) or not isinstance(binding.get('root'), str)
                    or not isinstance(binding.get('codexProjects'), list)
                    or not all(isinstance(v, str) for v in binding['codexProjects'])):
                raise ValueError('Invalid archive project binding')
        return state
    except FileNotFoundError:
        return None
    except (ValueError, TypeError, AttributeError):
        # A damaged baseline is never evidence of deletion.
        return {'invalid': True}


def save_archive_state(path, state):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(str(temporary), str(path))


def archive_candidates(db, sources, roots, projects, previous, enabled):
    """Infer removal only from a readable source index and known ownership."""
    rows = db.execute("SELECT thread_id,project_id,payload_json,archived_at,deleted_at FROM orchestration_v2_projection_threads").fetchall()
    identity = getattr(roots, 'identity', None)
    registry = getattr(roots, 'registry', None)
    same_index = bool(previous and previous.get('identity') == identity and not previous.get('invalid'))
    known = set(previous['knownSources']) if same_index else set()
    bindings = dict(previous['projectBindings']) if same_index else {}
    # The first upgrade may encounter already-deleted imports. Require a live
    # matching imported chat to establish that this is the same Codex index.
    bootstrap = previous is None and any(
        row['thread_id'].startswith('import:codex:')
        and row['thread_id'].rsplit(':', 1)[-1] in sources for row in rows)
    trusted = enabled and (same_index or bootstrap)
    current_users = {key: value for key, value in sources.items() if user_source(value)}
    active_users = {key: value for key, value in current_users.items() if not value.get('archived')}
    removed_projects = set()
    for project in projects:
        pid, root = project['project_id'], normalize_project_path(project['workspace_root'])
        current = sorted(key for key, paths in roots.items()
                         if any(normalize_project_path(path) == root for path in paths))
        former = bindings.get(pid, {})
        formerly_bound = former.get('root') == root and bool(former.get('codexProjects'))
        active_at_root = any(normalize_project_path(s.get('cwd')) == root for s in active_users.values())
        missing_binding = formerly_bound and not any(key in (registry or []) for key in former['codexProjects'])
        stale_imports = any(row['project_id'] == pid and row['thread_id'].startswith('import:codex:') for row in rows)
        if (trusted and registry is not None and not current
                and (missing_binding or (bootstrap and stale_imports and not active_at_root))):
            removed_projects.add(pid)
        if current:
            bindings[pid] = dict(root=root, codexProjects=current)
    eligible, reasons = {}, {}
    if trusted:
        for row in rows:
            tid = row['thread_id']
            if not tid.startswith('import:codex:') or row['archived_at'] or row['deleted_at']:
                continue
            native = tid.rsplit(':', 1)[-1]
            source = sources.get(native)
            reason = None
            if source is None and (bootstrap or native in known):
                reason = 'Codex chat was removed from the source index.'
            elif source is not None and user_source(source) and source.get('archived'):
                reason = 'Codex chat is archived.'
            elif row['project_id'] in removed_projects:
                # A chat moved to a surviving Codex project is not deleted.
                if source is None or not source.get('project_id') or source.get('project_id') not in (registry or []):
                    reason = 'The linked Codex project was removed.'
            if reason is None:
                continue
            payload = json.loads(row['payload_json'])
            lineage = payload.get('lineage') or {}
            protected = (payload.get('historyOrigin') not in (None, 'v1_import')
                or any(payload.get(k) for k in ('branch', 'worktreePath', 'forkedFrom', 'delegatedFrom', 'handoff'))
                or any(lineage.get(k) for k in ('parentThreadId', 'relationshipToParent', 'sideChat', 'workflowStep'))
                or db.execute('SELECT 1 FROM orchestration_v2_projection_runs WHERE thread_id=? LIMIT 1', (tid,)).fetchone()
                or db.execute("SELECT 1 FROM orchestration_events WHERE stream_id=? AND (event_type LIKE 'run.%' OR event_type LIKE 'node.%') LIMIT 1", (tid,)).fetchone()
                or db.execute("SELECT 1 FROM orchestration_v2_projection_messages WHERE thread_id=? AND (run_id IS NOT NULL OR node_id IS NOT NULL OR streaming<>0) LIMIT 1", (tid,)).fetchone()
                or db.execute("SELECT 1 FROM provider_session_runtime WHERE thread_id=? AND status NOT IN ('stopped','idle') LIMIT 1", (tid,)).fetchone())
            providers = db.execute('SELECT payload_json FROM orchestration_v2_projection_provider_threads WHERE thread_id=?', (tid,)).fetchall()
            if len(providers) != 1:
                protected = True
            else:
                provider = json.loads(providers[0][0])
                reference = provider.get('nativeThreadRef') or {}
                protected = protected or (provider.get('id') != payload.get('activeProviderThreadId')
                    or provider.get('driver') != 'codex' or provider.get('providerInstanceId') != 'codex'
                    or reference.get('driver') != 'codex' or reference.get('nativeId') != native
                    or reference.get('strength') != 'strong'
                    or provider.get('status') not in ('idle', 'not_loaded') or provider.get('ownerNodeId') is not None
                    or provider.get('firstRunOrdinal') is not None or provider.get('lastRunOrdinal') is not None)
            if payload.get('historyOrigin') is None:
                try:
                    verify_empty_import(db, payload, native)
                except SyncError:
                    protected = True
            if protected:
                reasons[tid] = 'Source was removed, but T3 activity or ownership requires preserving this chat.'
            else:
                eligible[tid] = reason
    next_state = dict(version=1, identity=identity, knownSources=sorted(known | set(current_users)), projectBindings=bindings)
    return eligible, removed_projects, reasons, next_state


def build_plan(db_path: Path, codex_home: Path, cache_dir=None, writable_cache=False,
               archive_state=None, auto_archive=True):
    if type(auto_archive) is not bool:
        raise SyncError('auto_archive must be true or false.')
    sources, roots, index_signature = read_sources(codex_home)
    paths = {key:Path(value['rollout_path']) for key,value in sources.items() if value.get('rollout_path')}
    with readonly(db_path) as db:
        db.execute("BEGIN")
        verify_schema(db)
        token = snapshot_token(db)
        checkpoint_row = db.execute("SELECT last_sequence FROM orchestration_v2_projection_metadata "
                                    "WHERE projection_name='thread-projections'").fetchone()
        if checkpoint_row is None:
            raise SyncError("T3 projection checkpoint is unavailable.")
        checkpoint = checkpoint_row[0]
        events = []
        reports = []
        source_guards = {}
        diagnostics = []
        updates = []
        total = 0
        projects = [dict(row) for row in db.execute('SELECT * FROM projection_projects '
                    'WHERE deleted_at IS NULL AND archived_at IS NULL')]
        to_archive, removed_projects, preserved, next_archive_state = archive_candidates(
            db, sources, roots, projects, archive_state, auto_archive)
        project_reports = []
        existing_ids = {row[0] for row in db.execute('SELECT thread_id FROM orchestration_v2_projection_threads')}
        threads = db.execute("SELECT thread_id,title,payload_json FROM orchestration_v2_projection_threads "
                             "WHERE deleted_at IS NULL AND archived_at IS NULL AND (thread_id LIKE 'import:%' "
                             "OR json_extract(payload_json,'$.providerInstanceId')='codex') "
                             "ORDER BY json_extract(payload_json,'$.historyOrigin') IS NOT NULL,thread_id").fetchall()
        for row in threads:
            thread_id = row["thread_id"]
            thread = json.loads(row["payload_json"])
            native_id = thread_id.rsplit(":", 1)[-1]
            report = {"threadId": thread_id, "title": row["title"], "messages": 0}
            try:
                if thread_id in to_archive:
                    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
                    thread.update(id=thread_id, archivedAt=now, updatedAt=now)
                    event = metadata_event(thread)
                    event['type'] = 'thread.archived'
                    events.append(event)
                    report.update(status='ready', action='archive', reason=to_archive[thread_id])
                    reports.append(report)
                    continue
                if thread_id in preserved:
                    raise SyncError(preserved[thread_id])
                if thread.get('projectId') in removed_projects:
                    destination = matching_project(sources.get(native_id, {}), projects, roots)
                    if destination is None or destination['project_id'] == thread.get('projectId'):
                        raise SyncError('Removed project has a preserved T3 chat; updates are paused.')
                if thread.get("modelSelection", {}).get("instanceId") != "codex" and not thread_id.startswith("import:codex:"):
                    continue
                has_runs = db.execute("SELECT 1 FROM orchestration_v2_projection_runs WHERE thread_id=? LIMIT 1", (thread_id,)).fetchone() is not None
                if not thread_id.startswith('import:'):
                    if not has_runs:
                        continue
                    linked = db.execute('SELECT payload_json FROM orchestration_v2_projection_provider_threads WHERE provider_thread_id=? AND thread_id=?',
                                        (thread.get('activeProviderThreadId'), thread_id)).fetchone()
                    native_id = (json.loads(linked[0]).get('nativeThreadRef') or {}).get('nativeId') if linked else None
                hydrate = thread.get('historyOrigin') is None and not has_runs
                if hydrate:
                    verify_empty_import(db, thread, native_id)
                elif thread.get("historyOrigin") != "v1_import" and not has_runs:
                    raise SyncError("Chat no longer has an imported-history baseline.")
                # Include pending T3-native run events as well as materialized projections.
                if db.execute("SELECT 1 FROM orchestration_events WHERE stream_id=? AND sequence>? "
                              "AND event_type IN ('run.created','run.updated','thread.deleted') LIMIT 1",
                              (thread_id, checkpoint)).fetchone():
                    raise SyncError("Chat has pending native activity; deferred.")
                if has_runs and db.execute('SELECT 1 FROM orchestration_events WHERE stream_id=? AND sequence>? LIMIT 1',
                                           (thread_id, checkpoint)).fetchone():
                    raise SyncError('Native chat projections are not caught up; deferred.')
                if native_id not in paths:
                    raise SyncError("Codex source session is unavailable.")
                if has_runs and (not user_source(sources[native_id]) or sources[native_id].get('archived')):
                    raise SyncError('Native Codex source is archived or is not a user chat; left unchanged.')
                project = matching_project(sources[native_id], projects, roots)
                if hydrate and (project is None or project['project_id'] != thread.get('projectId')):
                    raise SyncError('Empty chat no longer matches its active Codex project; left unchanged.')
                moved = project is not None and thread.get('projectId') != project['project_id']
                if has_runs:
                    owner_project = next((p for p in projects if p['project_id'] == thread.get('projectId')), None)
                    expected_cwd = thread.get('worktreePath') or (owner_project or {}).get('workspace_root')
                    if not expected_cwd or normalize_project_path(expected_cwd) != normalize_project_path(sources[native_id].get('cwd')):
                        raise SyncError('Chat was continued inside T3; source workspace differs; left unchanged.')
                    moved = False  # Native workspace/provider settings always remain T3-owned.
                if moved and (thread.get('worktreePath') or thread.get('branch')):
                    raise SyncError('Imported chat has T3 branch/worktree settings; project move is paused.')
                records, guards = transcript_records(native_id, paths[native_id], paths,
                    cache_dir=cache_dir, writable=writable_cache, diagnostics=diagnostics)
                source = parse_messages(records)
                if hydrate:
                    visible = [message for message in source if not message.get('hidden', False)]
                    if not visible:
                        raise SyncError('Codex source has no completed visible messages yet.')
                    history = visible if len(visible) <= INITIAL_HISTORY_MESSAGES else [visible[0]] + visible[-(INITIAL_HISTORY_MESSAGES-1):]
                    if total + len(history) > MAX_BATCH_MESSAGES:
                        raise SyncError('Batch limit reached; empty chat history will be imported next launch.')
                    thread['historyOrigin'] = 'v1_import'
                    thread['updatedAt'] = max(thread['updatedAt'], history[-1]['createdAt'])
                    events.extend(history_events(thread_id, history, len(visible)-len(history)))
                    events.append(metadata_event(thread))
                    source_guards.update(guards)
                    total += len(history)
                    report.update(status='ready', action='hydrate', messages=len(history),
                                  omittedMessages=len(visible)-len(history))
                    reports.append(report)
                    continue
                existing = current_messages(db, thread_id, checkpoint)
                if has_runs:
                    additions = continuation_messages(db, thread, native_id, existing, source)
                elif any(message.get("runId") is not None or message.get("nodeId") is not None
                         or message.get("streaming") for message in existing):
                    raise SyncError("Chat contains native or streaming activity; left unchanged.")
                else:
                    additions = appended_messages(existing, source)
                max_ordinal = db.execute("SELECT COALESCE(MAX(ordinal),0) FROM orchestration_v2_projection_turn_items "
                                         "WHERE thread_id=?", (thread_id,)).fetchone()[0]
                max_ordinal = max(max_ordinal, db.execute(
                    "SELECT COALESCE(MAX(ordinal),0) FROM orchestration_v2_turn_item_positions WHERE thread_id=?",
                    (thread_id,)).fetchone()[0])
                for pending in db.execute("SELECT payload_json FROM orchestration_events WHERE stream_id=? "
                                          "AND sequence>? AND event_type='turn-item.updated'", (thread_id, checkpoint)):
                    max_ordinal = max(max_ordinal, json.loads(pending[0]).get("ordinal", 0))
                updates.append(dict(thread_id=thread_id, thread=thread, additions=additions,
                                    ordinal=max_ordinal, moved=moved, project=project,
                                    guards=guards, report=report))
            except (SyncError, OSError) as exc:
                report.update(status="skipped", reason=str(exc))
            reports.append(report)
        allocations = allocate_messages([len(update['additions']) for update in updates], MAX_BATCH_MESSAGES - total)
        for update, count in zip(updates, allocations):
            thread_id, thread, report = update['thread_id'], update['thread'], update['report']
            additions = update['additions'][:count]
            for index, message in enumerate(additions, update['ordinal'] + 1):
                events.extend(event_pair(thread_id, message, message.get('syncOrdinal', index)))
            if additions or update['moved']:
                thread['id'] = thread_id
                thread['updatedAt'] = max(thread['updatedAt'], additions[-1]['createdAt'] if additions else
                                         dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z'))
                if update['moved']:
                    thread['projectId'] = update['project']['project_id']
                events.append(metadata_event(thread))
                source_guards.update(update['guards'])
            total += count
            report.update(status='ready' if additions or update['moved'] else 'up_to_date', messages=count,
                          action='move' if update['moved'] else 'update',
                          remainingMessages=len(update['additions']) - count)
            if update['additions'] and not count and not update['moved']:
                report.update(status='skipped', reason='Batch limit reached; remaining messages will be synced next launch.')
        for native_id, source_info in sources.items():
            thread_id = 'import:codex:' + native_id
            if thread_id in existing_ids or native_id not in paths or not user_source(source_info) or source_info.get('archived'):
                continue
            report = {'threadId':thread_id, 'title':source_info.get('name') or source_info.get('title'),
                      'messages':0, 'action':'import'}
            try:
                project = matching_project(source_info, projects, roots)
                if project is None:
                    continue  # Only existing active T3 projects are eligible.
                owner = db.execute("SELECT thread_id FROM orchestration_v2_projection_provider_threads "
                    "WHERE driver='codex' AND provider_instance_id='codex' "
                    "AND json_extract(payload_json,'$.nativeThreadRef.nativeId')=? LIMIT 1", (native_id,)).fetchone()
                if owner:
                    raise SyncError('This native Codex chat is already owned by a T3 thread; left unchanged.')
                records, guards = transcript_records(native_id, paths[native_id], paths,
                    cache_dir=cache_dir, writable=writable_cache, diagnostics=diagnostics)
                visible = [m for m in parse_messages(records) if not m.get('hidden',False)]
                if not visible:
                    raise SyncError('No settled visible messages are available for the initial import.')
                history = visible if len(visible) <= INITIAL_HISTORY_MESSAGES else [visible[0]] + visible[-(INITIAL_HISTORY_MESSAGES-1):]
                if total + len(history) > MAX_BATCH_MESSAGES:
                    raise SyncError('Batch limit reached; this chat will be imported on a later launch.')
                initial, title = initial_thread_events(source_info, project, history, len(visible)-len(history))
                events.extend(initial)
                source_guards.update(guards)
                total += len(history)
                report.update(title=title, status='ready', messages=len(history), omittedMessages=len(visible)-len(history),
                              projectId=project['project_id'])
            except (SyncError,OSError) as exc:
                report.update(status='skipped',reason=str(exc))
            reports.append(report)
        for project in projects:
            pid = project['project_id']
            if pid not in removed_projects:
                continue
            children = db.execute('SELECT thread_id FROM orchestration_v2_projection_threads WHERE project_id=? AND archived_at IS NULL AND deleted_at IS NULL', (pid,)).fetchall()
            moved_out = {update['thread_id'] for update in updates if update['moved']
                         and update['project']['project_id'] != pid}
            if any(row[0] not in to_archive and row[0] not in moved_out for row in children):
                project_reports.append(dict(projectId=pid, action='preserve', reason='Project contains a preserved T3 chat.'))
                continue
            now = dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
            payload = dict(projectId=pid, archivedAt=now, updatedAt=now)
            events.append(dict(id=PREFIX+'archive-project:'+pid+':'+now, aggregateKind='project', projectId=pid,
                               type='project.meta-updated', occurredAt=now, payload=payload))
            project_reports.append(dict(projectId=pid, action='archive', reason='Linked Codex project was removed.'))
        return {"snapshot": token, "events": events, "sources": source_guards,
                "messages": total, "threads": reports, 'sourceReads':diagnostics,
                'codexHome':str(codex_home), 'codexIndex':index_signature,
                'projects':project_reports, 'archiveState':next_archive_state}


def apply_plan(db_path: Path, plan, backup_dir: Path, guard, node_exe=None):
    if guard():
        raise SyncError("T3 is running. Updates are deferred until it is fully closed.")
    if not plan["events"]:
        return None
    node_exe = node_exe or shutil.which("node.exe" if os.name == "nt" else "node")
    if not node_exe:
        raise SyncError("Node.js 22.13+ with node:sqlite is required.")
    with readonly(db_path) as db:
        compatibility = verify_schema(db)
    environment = dict(os.environ, NODE_NO_WARNINGS="1")
    worker = subprocess.Popen(
        [str(node_exe), str(Path(__file__).with_name("writer.cjs")), str(db_path.resolve())],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        encoding="utf-8", env=environment,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    try:
        worker.stdin.write(json_text(dict(compatibility, plan=plan)) + "\n")
        worker.stdin.flush()
        prepared = worker.stdout.readline()
        if not prepared:
            raise SyncError("Native SQLite writer could not start: " + worker.stderr.read()[-300:])
        ready = json.loads(prepared)
        if not ready.get("ready"):
            raise SyncError(ready.get("error", "Native SQLite preparation failed."))
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        backup_path = backup_dir / ("statev2-before-sync-" + stamp + ".sqlite")
        with readonly(db_path) as source, sqlite3.connect(str(backup_path), factory=ClosingConnection) as target:
            source.backup(target)
            if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise SyncError("Backup verification failed; no changes were made.")
        if guard():
            raise SyncError("T3 started during sync; the transaction was rolled back.")
        for path, identity in plan["sources"].items():
            unchanged = verify_guard(path, identity) if isinstance(identity,dict) else source_identity(Path(path)) == tuple(identity)
            if not unchanged:
                raise SyncError("Codex source changed during sync; the transaction was rolled back.")
        if plan.get('codexHome') and read_sources(plan['codexHome'])[2] != plan.get('codexIndex'):
            raise SyncError('Codex project membership changed during sync; the transaction was rolled back.')
        if guard():
            raise SyncError('T3 started while source fingerprints were checked; the transaction was rolled back.')
        worker.stdin.write('{"commit":true}\n')
        worker.stdin.flush()
        stdout, stderr = worker.communicate(timeout=15)
        responses = [json.loads(line) for line in stdout.splitlines() if line.strip()]
        if worker.returncode != 0 or not any(response.get("committed") for response in responses):
            raise SyncError(next((r["error"] for r in responses if "error" in r), stderr[-300:]))
        return str(backup_path)
    except BaseException:
        if worker.poll() is None:
            try:
                worker.communicate('{"commit":false}\n', timeout=10)
            except (subprocess.TimeoutExpired, OSError):
                worker.kill()
                worker.communicate()
        raise
    finally:
        for stream in (worker.stdin, worker.stdout, worker.stderr):
            if stream is not None and not stream.closed:
                stream.close()


def write_report(state_dir: Path, report):
    state_dir.mkdir(parents=True, exist_ok=True)
    report["at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    temporary = state_dir / "last-sync.tmp"
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(str(temporary), str(state_dir / "last-sync.json"))
    # Logs contain counts, identifiers and reasons, never message bodies.
    with (state_dir / "sync.log").open("a", encoding="utf-8") as log:
        log.write(json_text(report) + "\n")


def run(config, apply=False, launch=False):
    if launch and config.get('live_host_config'):
        live_config = Path(config['live_host_config'])
        if not live_config.is_file():
            raise SyncError('Live host configuration is missing. Re-enable or disable live mode.')
        subprocess.Popen([sys.executable, str(live_config.with_name('live_host.py')),
                          '--config', str(live_config), '--open'],
                         creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        return {'version':VERSION, 'status':'live_host_starting', 'messages':0}
    home = Path(config["t3_home"])
    exe = Path(config["t3_exe"])
    state_dir = Path(config["state_dir"])
    if not exe.is_file():
        raise SyncError("T3 executable is missing; update config.json after moving T3.")
    arguments = config.get('t3_args', [])
    if not isinstance(arguments, list) or not all(isinstance(arg, str) and '\0' not in arg for arg in arguments):
        raise SyncError('t3_args must be a list of argument strings.')
    if any(arg == '--base-dir' or arg.startswith('--base-dir=') for arg in arguments):
        raise SyncError('Use t3_home instead of --base-dir in t3_args so launch and sync use the same database.')
    with launch_lock(state_dir / "launch.lock"):
        report = {"version": VERSION, "status": "preview", "messages": 0, "threads": []}
        try:
            if t3_running(home, exe):
                report["status"] = "deferred_t3_running"
            else:
                plan = build_plan(home / "userdata" / "statev2.sqlite", Path(config["codex_home"]),
                                  state_dir / 'source-cache', writable_cache=apply,
                                  archive_state=load_archive_state(state_dir/'archive-state.json'),
                                  auto_archive=config.get('auto_archive', True))
                report.update(messages=plan["messages"], threads=plan["threads"],sourceReads=plan['sourceReads'], projects=plan['projects'])
                if apply:
                    backup = apply_plan(home / "userdata" / "statev2.sqlite", plan,
                                        state_dir / "backups", lambda: t3_running(home, exe), config.get("node_exe"))
                    report.update(status="synced" if backup else "up_to_date", backup=backup)
                    save_archive_state(state_dir/'archive-state.json', plan['archiveState'])
            write_report(state_dir, report)
        except Exception as exc:
            report.update(status="error", error=str(exc))
            write_report(state_dir, report)
        if launch:
            environment = dict(os.environ, T3CODE_HOME=str(home), CODEX_HOME=str(Path(config['codex_home']).resolve()))
            options = {'start_new_session': True, 'stdin': subprocess.DEVNULL,
                       'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL} if sys.platform in ('linux', 'darwin') else {}
            subprocess.Popen([str(exe)] + arguments, cwd=str(exe.parent), close_fds=True, env=environment, **options)
        return report


def main():
    if sys.platform in ('linux', 'darwin'):
        os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("config.json"))
    parser.add_argument("--apply", action="store_true", help="Append events, only when T3 is stopped")
    parser.add_argument("--launch", action="store_true", help="Sync, then launch T3 (or open its existing window)")
    parser.add_argument("--preview", action="store_true", help="Read-only plan, including when T3 is running")
    args = parser.parse_args()
    try:
        config = json.loads(args.config.read_text(encoding="utf-8-sig"))
        if args.preview:
            plan = build_plan(Path(config["t3_home"]) / "userdata" / "statev2.sqlite", Path(config["codex_home"]),
                              Path(config['state_dir']) / 'source-cache' if config.get('state_dir') else None,
                              archive_state=load_archive_state(Path(config['state_dir'])/'archive-state.json') if config.get('state_dir') else None,
                              auto_archive=config.get('auto_archive', True))
            report = {key: plan[key] for key in ("messages", "threads", 'sourceReads', 'projects')}
            report["status"] = "preview"
        else:
            report = run(config, apply=args.apply or args.launch, launch=args.launch)
        if sys.stdout is not None:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1 if report.get("status") == "error" else 0
    except Exception as exc:
        if sys.stderr is not None:
            print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
