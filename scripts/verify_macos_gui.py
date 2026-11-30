"""Native T3 GUI acceptance, restricted to disposable GitHub macOS runners."""
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import autosync
import macos


def pids():
    return set(map(int, subprocess.check_output(['/bin/ps', '-axo', 'pid='], text=True).split()))


def verify(root, home, codex, binary):
    if sys.platform != 'darwin' or os.environ.get('GITHUB_ACTIONS') != 'true':
        raise RuntimeError('GUI acceptance must run on a disposable GitHub macOS runner.')
    bundle = macos.app_bundle(binary)
    if bundle is None or autosync.t3_running(home, binary):
        raise RuntimeError('A stopped T3 app bundle is required.')
    before = pids()
    install, applications = root / 'installed', root / 'applications'
    subprocess.run([sys.executable, str(ROOT / 'scripts/install_macos.py'), '--t3-app', str(bundle),
        '--t3-home', str(home), '--codex-home', str(codex), '--install-dir', str(install),
        '--applications-dir', str(applications), '--no-desktop'], check=True, capture_output=True, text=True)
    config_path = install / 'config.json'
    config = json.loads(config_path.read_text())
    with socket.socket() as port_socket:
        port_socket.bind(('127.0.0.1', 0))
        port = port_socket.getsockname()[1]
    config['t3_args'] = ['--remote-debugging-address=127.0.0.1', '--remote-debugging-port=' + str(port), '--no-sandbox']
    config_path.write_text(json.dumps(config))
    transcript = codex / 'chat.jsonl'
    with transcript.open('a') as source:
        for role, text, at in [('user','Mac GUI question','2026-12-01T00:03:00.000Z'),
                               ('assistant','Mac GUI answer','2026-12-01T00:04:00.000Z')]:
            source.write(json.dumps(dict(type='response_item', timestamp=at,
                payload=dict(type='message', role=role, content=[dict(type='input_text',text=text)]))) + '\n')
        source.write(json.dumps(dict(type='event_msg',timestamp='2026-12-01T00:05:00.000Z',payload=dict(type='task_complete'))) + '\n')
    source_hash = hashlib.sha256(transcript.read_bytes()).hexdigest()
    environment = dict(os.environ, T3CODE_DISABLE_AUTO_UPDATE='true', T3CODE_TELEMETRY_ENABLED='false')
    environment.pop('ELECTRON_RUN_AS_NODE', None)

    def owned_processes():
        found = set()
        for pid in pids() - before:
            try:
                path = macos.process_path(pid)
                if path and bundle in path.parents:
                    found.add(pid)
            except OSError:
                continue
        return found

    try:
        # Execute the actual compiled launcher with a deterministic test environment.
        # Finder/Launch Services activation is separately covered by test_macos.py.
        script = applications / 'T3 Code (Auto Sync).app/Contents/Resources/Scripts/main.scpt'
        launch = subprocess.run(['/usr/bin/osascript', str(script)], env=environment,
            capture_output=True, text=True, timeout=45)
        if launch.returncode:
            raise RuntimeError(launch.stderr + launch.stdout)
        report = json.loads((home / 'codex-autosync/last-sync.json').read_text())
        assert report['status'] == 'synced' and report['messages'] == 2, report
        result = subprocess.run([config['node_exe'], str(ROOT / 'scripts/probe_macos_gui.cjs'),
            'http://127.0.0.1:' + str(port)], capture_output=True, text=True, timeout=110)
        if result.returncode:
            logs = home / 'userdata/logs/server-child.log'
            detail = logs.read_text(errors='replace')[-4000:] if logs.is_file() else ''
            raise RuntimeError(result.stderr + result.stdout + detail)
        assert hashlib.sha256(transcript.read_bytes()).hexdigest() == source_hash
        assert autosync.run(config, apply=True)['status'] == 'deferred_t3_running'
        with autosync.readonly(home / 'userdata/statev2.sqlite') as db:
            assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        with autosync.readonly(Path(report['backup'])) as db:
            assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        return json.loads(result.stdout)
    finally:
        # Terminate only fresh processes whose executable belongs to this temp app.
        for pid in owned_processes():
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        deadline = time.monotonic() + 5
        while owned_processes() and time.monotonic() < deadline:
            time.sleep(0.2)
        for pid in owned_processes():
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
