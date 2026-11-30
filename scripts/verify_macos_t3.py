"""Opt-in acceptance with an official native macOS T3 binary and disposable data.

No provider/model turn is started. This is not a synthetic schema fixture test.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import autosync as a


def verify(binary, entry=None, gui=False):
    if sys.platform != 'darwin':
        raise RuntimeError('Native macOS is required.')
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix='t3code-real-mac-') as temporary:
        root = Path(temporary).resolve()
        home, codex, project = root / 't3', root / 'codex', root / 'project'
        codex.mkdir()
        project.mkdir()
        environment = dict(os.environ, T3CODE_HOME=str(home))
        if entry:
            environment['ELECTRON_RUN_AS_NODE'] = '1'
        prefix = [str(binary)] + ([str(entry)] if entry else [])
        server = None

        def cli(*args):
            result = subprocess.run([*prefix, *args, '--base-dir', str(home)], cwd=str(project),
                env=environment, capture_output=True, text=True, timeout=60)
            if result.returncode:
                raise RuntimeError(result.stderr + result.stdout)
            return result.stdout

        def start():
            nonlocal server
            server = subprocess.Popen([*prefix, 'serve', '--base-dir', str(home)],
                cwd=str(project), env=environment, stdout=log, stderr=log)
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                if server.poll() is not None:
                    raise RuntimeError('T3 server exited: ' + (root / 'server.log').read_text())
                try:
                    runtime = json.loads((home / 'userdata/server-runtime.json').read_text())
                    if runtime['pid'] == server.pid and (home / 'userdata/statev2.sqlite').is_file():
                        return
                except (OSError, ValueError, KeyError):
                    pass
                time.sleep(0.2)
            raise RuntimeError('T3 server did not become ready: ' + (root / 'server.log').read_text())

        def stop():
            nonlocal server
            if server is not None and server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=10)
            server = None

        with (root / 'server.log').open('w') as log:
            try:
                start()
                with a.readonly(home / 'userdata/statev2.sqlite') as db:
                    exists = db.execute('SELECT 1 FROM projection_projects WHERE workspace_root=? AND deleted_at IS NULL', (str(project),)).fetchone()
                if not exists:
                    cli('project', 'add', str(project), '--title', 'Mac acceptance')
                stop()
                database = home / 'userdata/statev2.sqlite'
                with a.readonly(database) as db:
                    a.verify_schema(db)
                transcript = codex / 'chat.jsonl'
                records = [dict(type='session_meta', payload=dict(id='mac-native-acceptance', cwd=str(project)))]
                for role, text, at in [('user','Native Mac question','2026-12-01T00:00:00.000Z'),
                                       ('assistant','Native Mac answer','2026-12-01T00:01:00.000Z')]:
                    records.append(dict(type='response_item', timestamp=at,
                        payload=dict(type='message', role=role, content=[dict(type='input_text',text=text)])))
                records.append(dict(type='event_msg', timestamp='2026-12-01T00:02:00.000Z', payload=dict(type='task_complete')))
                transcript.write_text(''.join(json.dumps(row) + '\n' for row in records))
                source_hash = hashlib.sha256(transcript.read_bytes()).hexdigest()
                with sqlite3.connect(str(codex / 'state_5.sqlite'), factory=a.ClosingConnection) as db:
                    db.execute('CREATE TABLE threads(id TEXT,rollout_path TEXT,cwd TEXT,name TEXT,archived INTEGER)')
                    db.execute('INSERT INTO threads VALUES (?,?,?,?,0)',
                        ('mac-native-acceptance',str(transcript),str(project),'Native Mac acceptance'))
                config = dict(t3_home=str(home), codex_home=str(codex), t3_exe=str(binary),
                              state_dir=str(home / 'codex-autosync'), node_exe=__import__('shutil').which('node'))
                plan = a.build_plan(database, codex)
                assert plan['messages'] == 2, plan
                report = a.run(config, apply=True)
                assert report['status'] == 'synced' and report['messages'] == 2, report
                assert a.run(config, apply=True)['status'] == 'up_to_date'
                assert hashlib.sha256(transcript.read_bytes()).hexdigest() == source_hash
                for path in (database, Path(report['backup'])):
                    with a.readonly(path) as db:
                        assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
                start()
                listing = cli('thread', 'list', '--project', str(project), '--json')
                assert 'import:codex:mac-native-acceptance' in listing, listing
                shown = cli('thread', 'show', 'import:codex:mac-native-acceptance', '--json')
                assert 'Native Mac answer' in shown, shown
                assert a.run(config, apply=True)['status'] == 'deferred_t3_running'
                gui_result = {}
                if gui:
                    stop()
                    from verify_macos_gui import verify as verify_gui
                    gui_result = verify_gui(root, home, codex, binary)
                print(json.dumps(dict(platform=sys.platform, architecture=__import__('platform').machine(),
                    migration=81, schema=a.SUPPORTED_SCHEMA, import_messages=2, duplicate_prevention=True,
                    official_cli_readback=True, source_unchanged=True, integrity='ok', running_server_deferred=True,
                    **gui_result)))
            finally:
                stop()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('--entry', type=Path, help='Bundled desktop CLI entry; enables ELECTRON_RUN_AS_NODE')
    parser.add_argument('--gui', action='store_true', help='Also exercise the real app window on a disposable CI runner')
    args = parser.parse_args()
    verify(args.binary.resolve(), args.entry, args.gui)
