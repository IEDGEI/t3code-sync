"""Install a per-user macOS application and Desktop link; never write chat DBs."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import plistlib
import shlex
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
APP_NAME = 'T3 Code (Auto Sync).app'
MARKER = 'Contents/Resources/t3code-autosync.json'
FILES = {
    'src/autosync.py': 'autosync.py', 'src/transcripts.py': 'transcripts.py',
    'src/macos.py': 'macos.py', 'src/writer.cjs': 'writer.cjs',
    'README.md': 'README.md', 'README.ko.md': 'README.ko.md', 'LICENSE': 'LICENSE',
    'licenses/T3-CODE-MIT.txt': 'licenses/T3-CODE-MIT.txt',
    'docs/MACOS.md': 'docs/MACOS.md', 'docs/RECOVERY.md': 'docs/RECOVERY.md',
    'docs/VERIFICATION.md': 'docs/VERIFICATION.md',
    'docs/THIRD_PARTY_NOTICES.md': 'docs/THIRD_PARTY_NOTICES.md',
}


def bundle_executable(app):
    app = app.expanduser().resolve()
    if app.suffix != '.app':
        raise ValueError('--t3-app must point to a .app bundle.')
    with (app / 'Contents/Info.plist').open('rb') as handle:
        name = plistlib.load(handle)['CFBundleExecutable']
    if not isinstance(name, str) or Path(name).name != name or name in ('', '.', '..'):
        raise ValueError('Invalid CFBundleExecutable.')
    exe = app / 'Contents/MacOS' / name
    if not exe.is_file() or not os.access(exe, os.X_OK) or app not in exe.resolve().parents:
        raise ValueError('T3 bundle executable is missing or outside its bundle.')
    return exe


def discover_app(value):
    if value:
        return bundle_executable(Path(value))
    candidates = []
    for folder in (Path('/Applications'), Path.home() / 'Applications'):
        for app in folder.glob('T3*.app'):
            if app.name != APP_NAME:
                candidates.append(bundle_executable(app))
    if len(candidates) != 1:
        raise ValueError('Specify --t3-app /Applications/Your-T3.app; discovery requires one T3 app.')
    return candidates[0]


def node_executable(value):
    candidates = [value] if value else [shutil.which('node'), '/opt/homebrew/bin/node', '/usr/local/bin/node']
    for candidate in candidates:
        if candidate:
            path = Path(candidate).expanduser().absolute()
            if path.is_file() and os.access(path, os.X_OK):
                return path
    raise ValueError('Node.js not found; install Node 24.15+ or specify --node-exe.')


def apple_string(value):
    return '"' + str(value).replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\r', '\\r') + '"'


def launcher_source(python, install, node):
    paths = [str(node.parent), str(python.parent)] + os.environ.get('PATH', os.defpath).split(':')
    paths += ['/opt/homebrew/bin', '/usr/local/bin', '/usr/bin', '/bin', '/usr/sbin', '/sbin']
    search = ':'.join(dict.fromkeys(path for path in paths if path))
    args = [str(python), str(install / 'autosync.py'), '--config', str(install / 'config.json'), '--launch']
    command = 'PATH=' + shlex.quote(search) + ' ' + ' '.join(shlex.quote(arg) for arg in args)
    return 'do shell script ' + apple_string(command) + '\n'


def owned(app, install):
    if app.is_symlink() or not app.is_dir():
        return False
    try:
        marker = app / MARKER
        return not marker.is_symlink() and json.loads(marker.read_text(encoding='utf-8')) == {'install_dir': str(install)}
    except (OSError, ValueError):
        return False


def inspect_install(install):
    """Reject unrelated files and symlink traversal before copying or removing."""
    destinations = [install / name for name in list(FILES.values()) + ['config.json']]
    for destination in destinations:
        if destination.is_symlink() or any(parent.is_symlink() for parent in destination.parents if parent != install and install in parent.parents):
            raise ValueError('Refusing an installed path containing a symlink: ' + str(destination))
        if destination.exists() and not destination.is_file():
            raise ValueError('Installed file path is not a regular file: ' + str(destination))
    settings = None
    if (install / 'config.json').exists():
        settings = json.loads((install / 'config.json').read_text(encoding='utf-8'))
        # Accept the first preview's config as well as current installations.
        if not isinstance(settings, dict) or not isinstance(settings.get('macos_launcher'), str) or not settings['macos_launcher'] or not isinstance(settings.get('state_dir'), str) or not settings['state_dir']:
            raise ValueError('This folder is not an existing Mac Auto Sync installation.')
    if settings is None and any(path.exists() for path in destinations):
        raise ValueError('Choose a dedicated empty install directory; unrelated existing files will not be overwritten.')
    return settings


@contextlib.contextmanager
def install_locks(autosync, install, home):
    previous = inspect_install(install)
    locks = [home / 'codex-autosync/launch.lock']
    if previous:
        locks.append(Path(previous['state_dir']) / 'launch.lock')
    try:
        with contextlib.ExitStack() as stack:
            for path in sorted(set(path.resolve() for path in locks)):
                stack.enter_context(autosync.launch_lock(path))
            inspect_install(install)
            yield
    except autosync.SyncError as exc:
        raise ValueError('Auto Sync is busy; close the launcher before installing or removing it.') from exc


def replace_app(staged, app, install):
    previous = staged.parent / 'previous.app'
    if app.exists():
        if not owned(app, install):
            raise ValueError('Refusing to replace an unrelated application.')
        app.rename(previous)
    try:
        staged.rename(app)
    except BaseException:
        if previous.exists():
            previous.rename(app)
        raise


def remove_app(app, install):
    # Exact owned bundle only; never recurse into an arbitrary install/data folder.
    if app.name != APP_NAME or not owned(app, install) or app.resolve() != app.absolute():
        raise ValueError('Refusing to remove an unowned launcher: ' + str(app))
    shutil.rmtree(app)


def uninstall(install, preview):
    config = json.loads((install / 'config.json').read_text(encoding='utf-8'))
    app = Path(config['macos_launcher'])
    desktop = Path(config['macos_desktop']) if config.get('macos_desktop') else None
    if app.exists() and not owned(app, install):
        raise ValueError('Refusing to remove an unrelated application.')
    if not preview:
        if desktop and desktop.is_symlink() and desktop.resolve() == app:
            desktop.unlink()
        if app.exists():
            remove_app(app, install)
        for name in list(FILES.values()) + ['config.json']:
            (install / name).unlink(missing_ok=True)
        for path in (install / 'docs', install / 'licenses', install):
            try:
                path.rmdir()
            except OSError:
                pass
    return {'uninstalled': str(install), 'preview': preview,
            'preserved': 'All Codex/T3 data, sync backups, logs and caches'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--t3-app')
    parser.add_argument('--node-exe')
    parser.add_argument('--t3-home', type=Path, default=Path(os.environ.get('T3CODE_HOME', str(Path.home() / '.t3'))))
    parser.add_argument('--codex-home', type=Path, default=Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex'))))
    parser.add_argument('--install-dir', type=Path)
    parser.add_argument('--applications-dir', type=Path, default=Path.home() / 'Applications')
    parser.add_argument('--desktop-dir', type=Path, default=Path.home() / 'Desktop')
    parser.add_argument('--no-desktop', action='store_true')
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--uninstall', action='store_true')
    args = parser.parse_args(argv)
    try:
        if sys.platform != 'darwin' or sys.version_info < (3, 9):
            raise ValueError('macOS and Python 3.9+ are required.')
        os.umask(0o077)
        sys.path.insert(0, str(ROOT / 'src'))
        import autosync
        home, codex = args.t3_home.expanduser().resolve(), args.codex_home.expanduser().resolve()
        install = (args.install_dir or home / 'tools/codex-autosync').expanduser().resolve()
        previous = inspect_install(install)
        if args.uninstall:
            with contextlib.nullcontext() if args.preview else install_locks(autosync, install, home):
                result = uninstall(install, args.preview)
        else:
            exe, node = discover_app(args.t3_app), node_executable(args.node_exe)
            python = Path(sys.executable).absolute()
            versions = json.loads(subprocess.run([str(node), str(ROOT / 'scripts/check-runtime.cjs')],
                capture_output=True, text=True, check=True, env=dict(os.environ, NODE_NO_WARNINGS='1')).stdout)
            if tuple(map(int, versions['node'].split('.')[:3])) < (22, 13, 0):
                raise ValueError('Node.js 22.13+ with SQLite FTS5 is required; use 24.15+.')
            if not (codex / 'state_5.sqlite').is_file():
                raise ValueError('Local Codex history not found; open Codex or set --codex-home.')
            with autosync.readonly(home / 'userdata/statev2.sqlite') as db:
                autosync.verify_schema(db)
            app = args.applications_dir.expanduser().resolve() / APP_NAME
            desktop = None if args.no_desktop else args.desktop_dir.expanduser().resolve() / APP_NAME
            if desktop == app:
                desktop = None
            if app.exists() or app.is_symlink():
                if not owned(app, install):
                    raise ValueError('Refusing to replace an unrelated application: ' + str(app))
            if desktop and (desktop.exists() or desktop.is_symlink()):
                if not desktop.is_symlink() or desktop.resolve() != app:
                    raise ValueError('Refusing to replace an unrelated desktop item: ' + str(desktop))
            if app in install.parents or install == app or (desktop and (desktop in install.parents or install == desktop)):
                raise ValueError('Install directory cannot be inside a launcher.')
            original = next(p for p in exe.parents if p.suffix == '.app')
            if any(path == original or original in path.parents for path in (install, app, desktop, home / 'codex-autosync') if path):
                raise ValueError('Installation paths cannot be inside the original T3 application.')
            for source in FILES:
                if not (ROOT / source).is_file() or (ROOT / source).is_symlink():
                    raise ValueError('Package is incomplete: ' + source)
            config = dict(t3_home=str(home), codex_home=str(codex), t3_exe=str(exe),
                          node_exe=str(node), state_dir=str(home / 'codex-autosync'),
                          macos_launcher=str(app), macos_desktop=str(desktop) if desktop else None)
            if previous and 'auto_archive' in previous:
                if type(previous['auto_archive']) is not bool:
                    raise ValueError('auto_archive must be true or false.')
                config['auto_archive'] = previous['auto_archive']
            if not args.preview:
                with install_locks(autosync, install, home):
                    app.parent.mkdir(parents=True, exist_ok=True)
                    with tempfile.TemporaryDirectory(prefix='.t3code-autosync-', dir=str(app.parent)) as staging:
                        staged = Path(staging) / APP_NAME
                        source = Path(staging) / 'launcher.applescript'
                        source.write_text(launcher_source(python, install, node), encoding='utf-8')
                        subprocess.run(['/usr/bin/osacompile', '-o', str(staged), str(source)], check=True, capture_output=True)
                        info = staged / 'Contents/Info.plist'
                        with info.open('rb') as handle:
                            plist = plistlib.load(handle)
                        plist.update(LSUIElement=True, CFBundleIdentifier='io.github.iedgei.t3code-sync',
                                     CFBundleName='T3 Code (Auto Sync)')
                        with info.open('wb') as handle:
                            plistlib.dump(plist, handle)
                        (staged / MARKER).write_text(json.dumps({'install_dir': str(install)}), encoding='utf-8')
                        subprocess.run(['/usr/bin/codesign', '--force', '--sign', '-', str(staged)], check=True, capture_output=True)
                        install.mkdir(parents=True, exist_ok=True, mode=0o700)
                        for source, target in FILES.items():
                            destination = install / target
                            destination.parent.mkdir(parents=True, exist_ok=True)
                            if (ROOT / source).resolve() != destination.resolve():
                                shutil.copyfile(ROOT / source, destination)
                        (install / 'config.json').write_text(json.dumps(config, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
                        replace_app(staged, app, install)
                    if desktop:
                        desktop.parent.mkdir(parents=True, exist_ok=True)
                        if not desktop.is_symlink():
                            desktop.symlink_to(app, target_is_directory=True)
            result = dict(preview=args.preview, installed=str(install), config=config, runtime=versions)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError, plistlib.InvalidFileException) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
