"""Prepare/enable/revert the optional Windows live host using an existing install."""
import argparse
import json
from pathlib import Path
import shutil
import socket
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import autosync as a
import live_host as host
import live_runtime

FILES = ('autosync.py', 'transcripts.py', 'writer.cjs', 'live_worker.py',
         'live_server.mjs', 'live_runtime.py', 'live_host.py')


def preflight(config_path, t3_home, t3_exe, codex_home, preview=False):
    """Validate before installer writes; stop only its idle, recognized old host."""
    prospective = dict(t3_home=str(t3_home), t3_exe=str(t3_exe))
    with a.readonly(Path(t3_home) / 'userdata/statev2.sqlite') as db:
        if a.verify_schema(db)['migration'] != 130:
            raise a.SyncError('Default live installation requires T3 0.1.14. Use -Offline for launch-only sync.')
    live_runtime.read_module(Path(t3_exe).parent / 'resources/server.asar')
    primary = host.read_json(config_path, {})
    expected = config_path.parent / 'live-mode/config.json'
    if primary.get('live_host_config') and Path(primary['live_host_config']).resolve() != expected.resolve():
        raise a.SyncError('This install points to a different live host. Use its original install directory.')
    previous = host.read_json(expected, {})
    if previous and any(Path(previous.get(k, '')).resolve() != Path(value).resolve() for k, value in
                        (('t3_home', t3_home), ('t3_exe', t3_exe), ('codex_home', codex_home))):
        raise a.SyncError('Existing live data paths differ. Reuse the original installation paths.')
    owned = host.own_host(previous) if previous else None
    if not preview:
        if host.desktop_pids(prospective):
            raise a.SyncError('Finish T3 work and fully close the PC T3 windows, then run Install.cmd again.')
        if owned:
            if host.busy(previous):
                raise a.SyncError('T3 has active work. Finish it before upgrading.')
            host.stop(previous)
            deadline = time.monotonic() + 15
            while host.alive(owned['hostPid']) and time.monotonic() < deadline:
                time.sleep(.1)
            if host.alive(owned['hostPid']):
                raise a.SyncError('The previous host has not exited; installation is deferred.')
        if a.t3_running(Path(t3_home), Path(t3_exe)):
            raise a.SyncError('Fully close the T3 server before installing live sync.')
    return dict(live=True, intervalSeconds=300, managedUpgrade=bool(owned))


def prepare(config_path, lifetime='desktop'):
    config = host.read_json(config_path)
    destination = config_path.parent / 'live-mode'
    if (destination / 'config.json').exists() and host.own_host(host.read_json(destination / 'config.json')):
        raise a.SyncError('Stop the live host before upgrading it.')
    with a.readonly(Path(config['t3_home']) / 'userdata/statev2.sqlite') as db:
        if a.verify_schema(db)['migration'] != 130:
            raise a.SyncError('Live mode requires the verified T3 0.1.14 schema.')
    live_runtime.read_module(Path(config['t3_exe']).parent / 'resources/server.asar')
    destination.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copyfile(ROOT / 'src' / name, destination / name)
    previous = host.read_json(destination / 'config.json', {})
    config.update(live_sync=True, python_exe=sys.executable, live_interval_seconds=300, live_host_lifetime=lifetime,
                  live_runtime_dir=str(destination / 'runtime'), live_original_config=str(config_path.resolve()))
    if type(previous.get('live_port')) is int and 0 < previous['live_port'] < 65536:
        config['live_port'] = previous['live_port']  # Preserve desktop pairing on upgrades.
    else:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            config['live_port'] = sock.getsockname()[1]
    live_runtime.prepare(config['t3_exe'], destination / 'runtime')
    host.write_json(destination / 'config.json', config)
    return destination / 'config.json'


def activate(config_path):
    config = host.read_json(config_path)
    original = Path(config['live_original_config'])
    if a.t3_running(Path(config['t3_home']), Path(config['t3_exe'])):
        raise a.SyncError('Preparation is complete. Fully close T3 once, then run Enable-Live.cmd again.')
    live_runtime.validate(config)
    settings_path = Path(config['t3_home']) / 'userdata/desktop-settings.json'
    settings = host.read_json(settings_path, {})
    backup = config_path.parent / 'before-live'
    backup.mkdir(exist_ok=True)
    # Preserve the first baseline across repeated setup attempts.
    if not (backup / 'original-config.json').exists():
        shutil.copyfile(original, backup / 'original-config.json')
        shutil.copyfile(original.parent / 'autosync.py', backup / 'autosync.py')
        host.write_json(backup / 'local-environment.json', dict(present='localEnvironmentEnabled' in settings,
                        value=settings.get('localEnvironmentEnabled')))
    settings['localEnvironmentEnabled'] = False
    host.write_json(settings_path, settings)
    (Path(config['state_dir']) / 'live-host-error.json').unlink(missing_ok=True)
    try:
        host.start(config, config_path)
    except Exception:
        restore_settings(config, backup)
        raise
    primary = host.read_json(original)
    primary['live_host_config'] = str(config_path.resolve())
    for name in ('autosync.py', 'transcripts.py', 'writer.cjs'):
        shutil.copyfile(ROOT / 'src' / name, original.parent / name)
    host.write_json(original, primary)


def restore_settings(config, backup):
    filename = Path(config['t3_home']) / 'userdata/desktop-settings.json'
    current = host.read_json(filename, {})
    previous = host.read_json(backup / 'local-environment.json')
    if previous['present']:
        current['localEnvironmentEnabled'] = previous['value']
    else:
        current.pop('localEnvironmentEnabled', None)
    host.write_json(filename, current)


def revert(config_path):
    config = host.read_json(config_path)
    if host.own_host(config):
        host.stop(config)
    backup = config_path.parent / 'before-live'
    if not (backup / 'original-config.json').is_file():
        raise a.SyncError('No activation backup was found.')
    restore_settings(config, backup)
    original = Path(config['live_original_config'])
    shutil.copyfile(backup / 'original-config.json', original)
    # Keep the current planner/parser/writer together; an old planner cannot
    # use a newer writer's snapshot format after disabling live mode.
    for name in ('autosync.py', 'transcripts.py', 'writer.cjs'):
        shutil.copyfile(ROOT / 'src' / name, original.parent / name)
    config['live_sync'] = False
    host.write_json(config_path, config)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('preflight', 'prepare', 'activate', 'revert'))
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--lifetime', choices=('desktop', 'background'), default='desktop')
    parser.add_argument('--t3-home', type=Path)
    parser.add_argument('--t3-exe', type=Path)
    parser.add_argument('--codex-home', type=Path)
    parser.add_argument('--preview', action='store_true')
    args = parser.parse_args()
    try:
        if sys.platform != 'win32':
            raise a.SyncError('Live setup currently supports Windows only.')
        result = (preflight(args.config.resolve(), args.t3_home, args.t3_exe, args.codex_home, args.preview)
                  if args.action == 'preflight' else prepare(args.config.resolve(), args.lifetime) if args.action == 'prepare'
                  else globals()[args.action](args.config.resolve()))
        print(json.dumps({'ok': True, 'config': str(result or args.config)}))
    except Exception as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}))
        sys.exit(1)
