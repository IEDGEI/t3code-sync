"""Opt-in acceptance with an official native T3 binary and disposable data.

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


def verify(binary, entry=None, gui=False, empty_import=False, archive=False):
    if gui and sys.platform != 'darwin':
        raise RuntimeError('The GUI launcher check requires native macOS.')
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix='t3code-real-mac-') as temporary:
        root = Path(temporary).resolve()
        home, codex, project = root / 't3', root / 'codex', root / 'project'
        codex.mkdir()
        project.mkdir()
        environment = dict(os.environ, T3CODE_HOME=str(home), T3CODE_TELEMETRY_ENABLED='false')
        if entry:
            environment['ELECTRON_RUN_AS_NODE'] = '1'
        prefix = [str(binary)] + ([str(entry)] if entry else [])
        server = None

        def cli(*args):
            result = subprocess.run([*prefix, *args, '--base-dir', str(home)], cwd=str(project),
                env=environment, capture_output=True, text=True, encoding='utf-8', timeout=60,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            if result.returncode:
                raise RuntimeError(result.stderr + result.stdout)
            return result.stdout

        def start():
            nonlocal server
            server = subprocess.Popen([*prefix, 'serve', '--base-dir', str(home)],
                cwd=str(project), env=environment, stdout=log, stderr=log,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                if server.poll() is not None:
                    raise RuntimeError('T3 server exited: ' + (root / 'server.log').read_text(encoding='utf-8'))
                try:
                    runtime = json.loads((home / 'userdata/server-runtime.json').read_text())
                    if runtime['pid'] == server.pid and (home / 'userdata/statev2.sqlite').is_file():
                        return
                except (OSError, ValueError, KeyError):
                    pass
                time.sleep(0.2)
            raise RuntimeError('T3 server did not become ready: ' + (root / 'server.log').read_text(encoding='utf-8'))

        def stop():
            nonlocal server
            if server is not None and server.poll() is None:
                if os.name == 'nt':
                    # Windows terminate() leaves CLI discovery children holding
                    # the disposable project directory open.
                    subprocess.run(['taskkill', '/PID', str(server.pid), '/T', '/F'],
                        capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
                else:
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
                    compatibility = a.verify_schema(db)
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
                    if archive:
                        db.execute('ALTER TABLE threads ADD COLUMN project_id TEXT')
                        db.execute('CREATE TABLE projects(id TEXT PRIMARY KEY)')
                        db.execute('CREATE TABLE project_roots(project_id TEXT, path TEXT, position INTEGER)')
                        db.execute("INSERT INTO projects VALUES ('acceptance-project')")
                        db.execute("INSERT INTO project_roots VALUES ('acceptance-project',?,0)", (str(project),))
                        db.execute("UPDATE threads SET project_id='acceptance-project'")
                config = dict(t3_home=str(home), codex_home=str(codex), t3_exe=str(binary),
                              state_dir=str(home / 'codex-autosync'), node_exe=__import__('shutil').which('node'))
                plan = a.build_plan(database, codex)
                if empty_import:
                    # Reproduce a native Codex link: thread/provider only,
                    # not_loaded, no historyOrigin, runtime or messages.
                    seed = dict(plan, events=[e for e in plan['events'] if e['type'] in ('thread.created', 'provider-thread.updated')])
                    a.apply_plan(database, seed, home / 'seed-backups', lambda: a.t3_running(home, binary))
                    sql = """DELETE FROM provider_session_runtime;
                        UPDATE orchestration_v2_projection_threads SET payload_json=json_remove(payload_json,'$.historyOrigin');
                        UPDATE orchestration_v2_projection_provider_threads SET status='not_loaded',payload_json=json_set(payload_json,'$.status','not_loaded');
                        UPDATE orchestration_events SET event_id='native:'||event_id,payload_json=json_remove(payload_json,'$.historyOrigin');"""
                    subprocess.run([config['node_exe'], '-e', "const d=new(require('node:sqlite').DatabaseSync)(process.argv[1]);d.exec(process.argv[2]);d.close();",
                        str(database), sql], check=True, capture_output=True,
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                    plan = a.build_plan(database, codex)
                    assert plan['threads'][0]['action'] == 'hydrate', plan['threads']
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
                if not gui:
                    stop()
                    with transcript.open('a', encoding='utf-8') as stream:
                        for role, text in [('user', 'Followup question'), ('assistant', 'Followup answer')]:
                            stream.write(json.dumps(dict(type='response_item', timestamp='2026-12-02T00:00:00.000Z',
                                payload=dict(type='message', role=role, content=[dict(type='input_text', text=text)]))) + '\n')
                        stream.write(json.dumps(dict(type='event_msg', timestamp='2026-12-02T00:01:00.000Z',
                            payload=dict(type='task_complete'))) + '\n')
                    followup_hash = hashlib.sha256(transcript.read_bytes()).hexdigest()
                    followup = a.run(config, apply=True)
                    assert followup['status'] == 'synced' and followup['messages'] == 2, followup
                    assert a.run(config, apply=True)['status'] == 'up_to_date'
                    assert hashlib.sha256(transcript.read_bytes()).hexdigest() == followup_hash
                    with a.readonly(database) as db:
                        assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
                        if compatibility['migration'] == 130:
                            assert db.execute('SELECT item_count FROM orchestration_v2_projection_thread_item_counts').fetchone()[0] == 4
                    start()
                    assert 'Followup answer' in cli('thread', 'show', 'import:codex:mac-native-acceptance', '--json')
                gui_result = {}
                if archive:
                    stop()
                    with sqlite3.connect(str(codex / 'state_5.sqlite'), factory=a.ClosingConnection) as db:
                        db.execute('DELETE FROM threads')
                        db.execute('DELETE FROM project_roots')
                        db.execute('DELETE FROM projects')
                    archived = a.run(config, apply=True)
                    assert archived['status'] == 'synced' and archived['messages'] == 0, archived
                    assert a.run(config, apply=True)['status'] == 'up_to_date'
                    start()
                    listing = cli('thread', 'list', '--project', str(project), '--json')
                    assert 'import:codex:mac-native-acceptance' not in listing, listing
                    # T3 0.1.14 has no `project list` CLI. Check its persisted
                    # project archive flag after the official server restarts.
                    for path in (database, Path(archived['backup'])):
                        with a.readonly(path) as db:
                            assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
                            assert db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_messages').fetchone()[0] == 4
                    with a.readonly(database) as db:
                        assert db.execute('SELECT archived_at FROM orchestration_v2_projection_threads').fetchone()[0]
                        assert db.execute('SELECT archived_at FROM projection_projects').fetchone()[0]
                    assert hashlib.sha256(transcript.read_bytes()).hexdigest() == followup_hash
                if gui:
                    stop()
                    from verify_macos_gui import verify as verify_gui
                    gui_result = verify_gui(root, home, codex, binary)
                print(json.dumps(dict(platform=sys.platform, architecture=__import__('platform').machine(),
                    migration=compatibility['migration'], schema=compatibility['schema'], import_messages=2, duplicate_prevention=True,
                    official_cli_readback=True, source_unchanged=True, integrity='ok', running_server_deferred=True,
                    append_messages=2,
                    empty_native_import=empty_import,
                    archive_readback=archive,
                    **gui_result)))
            finally:
                stop()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('--entry', type=Path, help='Bundled desktop CLI entry; enables ELECTRON_RUN_AS_NODE')
    parser.add_argument('--gui', action='store_true', help='Also exercise the real app window on a disposable CI runner')
    parser.add_argument('--empty-import', action='store_true', help='Start with a title-only native Codex import')
    parser.add_argument('--archive', action='store_true', help='Delete synthetic Codex records and verify T3 archive after restart')
    args = parser.parse_args()
    if args.gui and args.archive:
        parser.error('--gui and --archive are separate acceptance scenarios')
    verify(args.binary.resolve(), args.entry, args.gui, args.empty_import, args.archive)
