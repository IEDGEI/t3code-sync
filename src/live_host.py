"""Windows host for the optional, pinned T3 live-sync server."""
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
    # T3 briefly locks/replaces its runtime file during startup on Windows.
    for attempt in range(20):
        try:
            return json.loads(Path(path).read_text(encoding='utf-8-sig'))
        except FileNotFoundError:
            return default
        except (PermissionError, json.JSONDecodeError):
            if attempt == 19:
                raise
            time.sleep(.05)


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
    # The default native Codex provider must resume from the same history we import.
    # Explicit per-provider home settings in T3 still take precedence.
    env['CODEX_HOME'] = str(Path(config['codex_home']).resolve())
    # Access from other devices uses the existing authenticated T3 Connect
    # configuration. This installer opens no firewall or public listener.
    env.pop('T3CODE_DESKTOP_WS_URL', None)
    env.pop('T3CODE_DESKTOP_BOOTSTRAP_TOKEN', None)
    return env


def busy(config):
    with a.readonly(Path(config['t3_home']) / 'userdata/statev2.sqlite') as db:
        return bool(db.execute("SELECT 1 FROM orchestration_v2_projection_runs WHERE status NOT IN "
            "('completed','interrupted','failed','cancelled','rolled_back') LIMIT 1").fetchone())


def desktop_pids(config):
    """Visible native windows belonging to this T3 executable (minimized counts).

    Do not watch the launcher's PID: Electron can hand off to an existing app.
    A headless server and renderer processes have no top-level visible window.
    Inventory only; this function never closes a window or signals a process.
    """
    from ctypes import wintypes as w
    user = ctypes.WinDLL('user32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    user.EnumWindows.argtypes = [callback_type, w.LPARAM]
    user.EnumWindows.restype = w.BOOL
    user.IsWindowVisible.argtypes = [w.HWND]
    user.IsWindowVisible.restype = w.BOOL
    user.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
    kernel.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    kernel.OpenProcess.restype = w.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
    kernel.QueryFullProcessImageNameW.restype = w.BOOL
    kernel.CloseHandle.argtypes = [w.HANDLE]
    candidates = {pid for pid, name in a._windows_processes()
                  if name.casefold() == Path(config['t3_exe']).name.casefold()}
    visible = set()

    @callback_type
    def visit(window, _):
        if user.IsWindowVisible(window):
            pid = w.DWORD()
            user.GetWindowThreadProcessId(window, ctypes.byref(pid))
            if pid.value in candidates:
                visible.add(pid.value)
        return True

    if not user.EnumWindows(visit, 0):
        raise a.SyncError('Cannot inspect T3 windows; keeping the server running.')
    target = os.path.normcase(os.path.realpath(config['t3_exe']))
    result = set()
    for pid in visible:
        handle = kernel.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
        if not handle:
            if not alive(pid):
                continue  # Window closed while inventory was collected.
            raise a.SyncError('Cannot identify a T3 window; keeping the server running.')
        try:
            size = w.DWORD(32768)
            path = ctypes.create_unicode_buffer(size.value)
            if not kernel.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)):
                if not alive(pid):
                    continue
                raise a.SyncError('Cannot identify a T3 window; keeping the server running.')
            if os.path.normcase(os.path.realpath(path.value)) == target:
                result.add(pid)
        finally:
            kernel.CloseHandle(handle)
    return result


class DesktopLifetime:
    """Wait for startup, then stop after the last window closes and T3 is idle."""
    def __init__(self, started):
        self.started = started
        self.seen = False
        self.absent_since = None

    def should_stop(self, pids, now):
        if pids is None:  # Unknown inventory must never count as a closed app.
            self.absent_since = None
            return False
        if pids:
            self.seen = True
            self.absent_since = None
            return False
        if not self.seen:
            return now - self.started >= 90
        if self.absent_since is None:
            self.absent_since = now
        return now - self.absent_since >= 3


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
        try:
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline and process.poll() is None:
                if runtime(config).get('pid') == process.pid:
                    break
                time.sleep(.2)
            else:
                raise a.SyncError('Background T3 startup failed. Check the port and the T3 server logs.')
        except Exception:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=20)
            raise
        lifetime = config.get('live_host_lifetime', 'background')
        monitor = DesktopLifetime(time.monotonic()) if lifetime == 'desktop' else None
        host_state = dict(status='running', hostPid=os.getpid(), serverPid=process.pid,
            startedAt=dt.datetime.now(dt.timezone.utc).isoformat(), port=config['live_port'], lifetime=lifetime)
        write_json(state / 'live-host.json', host_state)
        reason = 'server_exited'
        while process.poll() is None:
            auto_stop = False
            if monitor:
                try:
                    auto_stop = monitor.should_stop(desktop_pids(config), time.monotonic())
                    warning = None
                except (OSError, a.SyncError):
                    monitor.should_stop(None, time.monotonic())
                    warning = 'Window monitoring unavailable; the server is being kept running.'
                if host_state.get('monitorWarning') != warning:
                    host_state['monitorWarning'] = warning
                    write_json(state / 'live-host.json', host_state)
            requested = stop.exists()
            if requested or auto_stop:
                if requested:
                    stop.unlink(missing_ok=True)
                if busy(config):
                    if requested:
                        write_json(state / 'live-stop-result.json', dict(stopped=False, reason='T3 has an active run. Finish it before stopping.'))
                else:
                    # Only our child handle, never another T3/Codex process.
                    process.terminate()
                    process.wait(timeout=20)
                    reason = 'requested' if requested else 'desktop_closed' if monitor.seen else 'desktop_start_timeout'
                    if requested:
                        write_json(state / 'live-stop-result.json', dict(stopped=True))
                    break
            time.sleep(1)
        write_json(state / 'live-host.json', dict(status='stopped', hostPid=os.getpid(), exitCode=process.returncode,
            reason=reason, lifetime=lifetime))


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
        if not own_host(config):
            return  # Desktop-close shutdown won the race with this request.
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
