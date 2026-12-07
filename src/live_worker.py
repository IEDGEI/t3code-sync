"""Read-only planning for the in-process T3 live bridge; never write the live DB."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

import autosync as a


def source_stamp(config):
    sources, roots, signature = a.read_sources(Path(config['codex_home']))
    entries = []
    for key, source in sorted(sources.items()):
        if not a.user_source(source) or not source.get('rollout_path'):
            continue
        path = Path(source['rollout_path'])
        try:
            s = path.stat()
            # A bounded tail is just a wake-up hint. The planner still verifies
            # the entire retained prefix before trusting history. Tool output
            # and unfinished assistant tokens need not trigger multi-GB reads.
            with path.open('rb') as stream:
                offset = max(0, s.st_size - 1024 * 1024)
                stream.seek(offset)
                tail = stream.read(1024 * 1024)
            cursor, completed = offset, None
            for line in tail.splitlines(keepends=True):
                cursor += len(line)
                if not line.endswith(b'\n') or (b'task_complete' not in line and b'turn_aborted' not in line):
                    continue
                try:
                    record = json.loads(line)
                    if record.get('type') == 'event_msg' and record.get('payload', {}).get('type') in ('task_complete','turn_aborted'):
                        completed = [cursor, hashlib.sha256(line).hexdigest()]
                except (ValueError, AttributeError):
                    pass
            entries.append([key, str(path), s.st_dev, s.st_ino, completed])
        except FileNotFoundError:
            entries.append([key, str(path), None])
    return hashlib.sha256(a.json_text([signature, entries]).encode()).hexdigest()


def plan_update(config):
    home, state = Path(config['t3_home']), Path(config['state_dir'])
    database = home / 'userdata/statev2.sqlite'
    with a.launch_lock(state/'launch.lock'):
        plan = a.build_plan(database, Path(config['codex_home']), state/'source-cache',
            writable_cache=True, archive_state=a.load_archive_state(state/'archive-state.json'),
            auto_archive=config.get('auto_archive',True))
        plan['messages'] = sum(e['type'] == 'message.updated' for e in plan['events'])
        plan['remainingMessages'] = sum(t.get('remainingMessages',0) for t in plan['threads'])
        plan['retryBatch'] = any('Batch limit' in t.get('reason','') for t in plan['threads'])
        if plan['events']:
            for path, guard in plan['sources'].items():
                if not a.verify_guard(path,guard):
                    raise a.SyncError('Source changed while preparing a live update.')
            if a.read_sources(config['codex_home'])[2] != plan['codexIndex']:
                raise a.SyncError('Source membership changed while preparing a live update.')
            backups=state/'backups'
            backups.mkdir(parents=True,exist_ok=True)
            backup=backups/('statev2-before-live-'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')+'.sqlite')
            with a.readonly(database) as source, sqlite3.connect(str(backup),factory=a.ClosingConnection) as target:
                source.backup(target)
                if target.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                    raise a.SyncError('Live-update backup integrity check failed.')
                if a.snapshot_token(target) != plan['snapshot']:
                    raise a.SyncError('T3 changed while preparing the live-update backup; retry later.')
            plan['backup']=str(backup)
            # Bound only backups created by this live mode. Keep offline sync
            # and manual recovery backups untouched.
            keep = max(2, int(config.get('live_backup_count', 20)))
            older = sorted((p for p in backups.glob('statev2-before-live-*.sqlite')
                            if p.is_file() and not p.is_symlink()), reverse=True)[keep:]
            for path in older:
                if path.resolve().parent == backups.resolve():
                    path.unlink()
        # Windows inode values can exceed JavaScript's exact integer range.
        # Carry the baseline as opaque JSON so the server never rounds them.
        plan['archiveStateJson'] = a.json_text(plan['archiveState'])
        return {k:plan[k] for k in ('snapshot','events','messages','remainingMessages','retryBatch',
                                  'backup','archiveStateJson','threads','projects') if k in plan}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,required=True)
    parser.add_argument('--stamp',action='store_true')
    args=parser.parse_args()
    config=json.loads(args.config.read_text(encoding='utf-8-sig'))
    try:
        result={'stamp':source_stamp(config)} if args.stamp else plan_update(config)
        print(json.dumps(result,ensure_ascii=True,separators=(',',':')))
        return 0
    except Exception as exc:
        print(json.dumps({'error':str(exc)},ensure_ascii=True))
        return 1


if __name__ == '__main__':
    sys.exit(main())
