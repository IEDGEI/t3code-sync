"""Windows background host for the optional, pinned T3 live-sync server."""
import argparse
import ctypes
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import autosync as a
import live_runtime


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        return default


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)


def alive(pid):
    return type(pid) is int and pid > 0 and any(p == pid for p, _ in a._windows_processes())


def runtime(config):
    return read_json(Path(config['t3_home']) / 'userdata/server-runtime.json', {})


def own_host(config):
    state = read_json(Path(config['state_dir']) / 'live-host.json', {})
    actual = runtime(config)
    if (state.get('status') == 'running' and state.get('serverPid') == actual.get('pid')
            and alive(state.get('hostPid')) and alive(state.get('serverPid'))):
        return state
    return None


def environment(config, config_path):
    env = dict(os.environ, ELECTRON_RUN_AS_NODE='1', T3CODE_HOME=config['t3_home'],
               T3CODE_PORT=str(config['live_port']), T3CODE_HOST='127.0.0.1', T3CODE_LAN='false', T3CODE_NO_BROWSER='1',
               T3CODE_SYNC_LIVE_MODULE=Path(__file__).with_name('live_server.mjs').as_uri(),
               T3CODE_SYNC_LIVE_CONFIG=str(config_path.resolve()))
    # Access from other devices uses the existing authenticated T3 Connect
    # configuration. This installer opens no firewall or public listener.
    env.pop('T3CODE_DESKTOP_WS_URL', None)
    env.pop('T3CODE_DESKTOP_BOOTSTRAP_TOKEN', None)
    return env


def busy(config):
    with a.readonly(Path(config['t3_home']) / 'userdata/statev2.sqlite') as db:
        return bool(db.execute("SELECT 1 FROM orchestration_v2_projection_runs WHERE status NOT IN "
            "('completed','interrupted','failed','cancelled','rolled_back') LIMIT 1").fetchone())


def serve(config, config_path):
    state = Path(config['state_dir'])
    state.mkdir(parents=True, exist_ok=True)
    with a.launch_lock(state / 'live-host.lock'):
        if alive(runtime(config).get('pid')):
            raise a.SyncError('A T3 server already owns this data folder. Close the local T3 server first.')
        if not config.get('live_sync'):
            raise a.SyncError('Live mode is not enabled.')
        settings = read_json(Path(config['t3_home']) / 'userdata/desktop-settings.json', {})
        if settings.get('localEnvironmentEnabled') is not False:
            raise a.SyncError('Disable the desktop local environment before starting the background host.')
        entry = live_runtime.validate(config)
        stop = state / 'live-stop.request'
        stop.unlink(missing_ok=True)
        process = subprocess.Popen([config['t3_exe'], str(entry), 'serve', '--base-dir', config['t3_home']],
            env=environment(config, config_path), cwd=str(Path(config['t3_exe']).parent),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and process.poll() is None:
            if runtime(config).get('pid') == process.pid:
                break
            time.sleep(.2)
        else:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=20)
            raise a.SyncError('Background T3 startup failed. Check the port and the T3 server logs.')
        write_json(state / 'live-host.json', dict(status='running', hostPid=os.getpid(), serverPid=process.pid,
            startedAt=dt.datetime.now(dt.timezone.utc).isoformat(), port=config['live_port']))
        while process.poll() is None:
            if stop.exists():
                stop.unlink()
                if busy(config):
                    write_json(state / 'live-stop-result.json', dict(stopped=False, reason='T3 has an active run. Finish it before stopping.'))
                else:
                    # Only our own child handle is terminated, after the user
                    # requests maintenance and all T3 runs have finished.
                    process.terminate()
                    process.wait(timeout=20)
                    write_json(state / 'live-stop-result.json', dict(stopped=True))
                    break
            time.sleep(1)
        write_json(state / 'live-host.json', dict(status='stopped', hostPid=os.getpid(), exitCode=process.returncode))


def start(config, config_path):
    if own_host(config):
        return
    if not config.get('live_sync'):
        raise a.SyncError('Live mode is disabled. Run Enable-Live.cmd to activate it.')
    if alive(runtime(config).get('pid')):
        raise a.SyncError('Close the T3 local server once to switch to the live background host.')
    pythonw = Path(config['python_exe']).with_name('pythonw.exe')
    (Path(config['state_dir']) / 'live-host-error.json').unlink(missing_ok=True)
    subprocess.Popen([str(pythonw), str(Path(__file__).resolve()), '--config', str(config_path.resolve()), '--serve'],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW)
    deadline = time.monotonic() + 65
    while time.monotonic() < deadline:
        if own_host(config):
            return
        error = read_json(Path(config['state_dir']) / 'live-host-error.json', {})
        if error and time.time() - error.get('time', 0) < 70:
            raise a.SyncError(error.get('error', 'Background host failed.'))
        time.sleep(.3)
    raise a.SyncError('Background host did not become ready. See live-host-error.json.')


def stop(config):
    if not own_host(config):
        raise a.SyncError('No updater-owned live host is running; nothing was stopped.')
    state = Path(config['state_dir'])
    (state / 'live-stop-result.json').unlink(missing_ok=True)
    (state / 'live-stop.request').write_text('stop\n', encoding='utf-8')
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        result = read_json(state / 'live-stop-result.json')
        if result:
            if not result['stopped']:
                raise a.SyncError(result['reason'])
            return
        time.sleep(.2)
    raise a.SyncError('The host did not acknowledge the stop request.')


def open_desktop(config, config_path, pair=False):
    start(config, config_path)
    args = [config['t3_exe']]
    if pair:
        # Official one-time localhost pairing. Never log the credential.
        entry = Path(config['live_runtime_dir']) / 'server.asar/apps/server/dist/bin.mjs'
        result = subprocess.run([config['t3_exe'], str(entry), 'pair', '--base-dir', config['t3_home'],
                '--label', 'T3 Auto Sync desktop'], env=environment(config, config_path),
            capture_output=True, text=True, encoding='utf-8', timeout=45,
            creationflags=subprocess.CREATE_NO_WINDOW)
        links = [line.split('App link: ', 1)[1].strip() for line in result.stdout.splitlines() if 'App link: ' in line]
        if result.returncode or len(links) != 1 or not links[0].startswith('t3code://pair'):
            raise a.SyncError('Could not create a local pairing link. The background server is still running.')
        args.append(links[0])
    env = dict(os.environ, T3CODE_HOME=config['t3_home'])
    env.pop('ELECTRON_RUN_AS_NODE', None)
    subprocess.Popen(args, env=env, cwd=str(Path(config['t3_exe']).parent),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=Path(__file__).with_name('config.json'))
    mode = parser.add_mutually_exclusive_group(required=True)
    for name in ('serve', 'start', 'open', 'pair-desktop', 'stop', 'status'):
        mode.add_argument('--' + name, action='store_true')
    args = parser.parse_args()
    config = None
    try:
        config = read_json(args.config)
        if sys.platform != 'win32':
            raise a.SyncError('This live host is verified on Windows only.')
        if args.serve:
            serve(config, args.config)
        elif args.start:
            start(config, args.config)
        elif args.stop:
            stop(config)
        elif args.status:
            print(json.dumps(own_host(config) or {'status': 'stopped'}))
        else:
            open_desktop(config, args.config, pair=args.pair_desktop)
        return 0
    except Exception as exc:
        if config:
            write_json(Path(config['state_dir']) / 'live-host-error.json', dict(time=time.time(), error=str(exc)))
        if sys.stderr is not None:
            print(str(exc), file=sys.stderr)
        elif not args.serve:
            ctypes.windll.user32.MessageBoxW(None, str(exc), 'T3 Auto Sync', 0x10)
        return 1


if __name__ == '__main__':
    sys.exit(main())
