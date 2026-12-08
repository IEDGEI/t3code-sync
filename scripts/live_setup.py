"""Prepare/enable/revert the optional Windows live host using an existing install."""
import argparse
import json
from pathlib import Path
import shutil
import socket
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import autosync as a
import live_host as host
import live_runtime

FILES = ('autosync.py', 'transcripts.py', 'writer.cjs', 'live_worker.py',
         'live_server.mjs', 'live_runtime.py', 'live_host.py')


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
    shutil.copyfile(ROOT / 'src/autosync.py', original.parent / 'autosync.py')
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
    shutil.copyfile(backup / 'autosync.py', original.parent / 'autosync.py')
    config['live_sync'] = False
    host.write_json(config_path, config)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'activate', 'revert'))
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--lifetime', choices=('desktop', 'background'), default='desktop')
    args = parser.parse_args()
    try:
        if sys.platform != 'win32':
            raise a.SyncError('Live setup currently supports Windows only.')
        result = (prepare(args.config.resolve(), args.lifetime) if args.action == 'prepare'
                  else globals()[args.action](args.config.resolve()))
        print(json.dumps({'ok': True, 'config': str(result or args.config)}))
    except Exception as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}))
        sys.exit(1)
