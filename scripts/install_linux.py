"""Install a per-user Linux launcher without touching conversation databases."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    'src/autosync.py': 'autosync.py', 'src/transcripts.py': 'transcripts.py',
    'src/writer.cjs': 'writer.cjs', 'README.md': 'README.md', 'README.ko.md': 'README.ko.md',
    'LICENSE': 'LICENSE', 'licenses/T3-CODE-MIT.txt': 'licenses/T3-CODE-MIT.txt',
    'docs/RECOVERY.md': 'docs/RECOVERY.md', 'docs/LINUX.md': 'docs/LINUX.md',
    'docs/VERIFICATION.md': 'docs/VERIFICATION.md',
    'docs/THIRD_PARTY_NOTICES.md': 'docs/THIRD_PARTY_NOTICES.md',
}
ENTRY_NAME = 't3code-autosync.desktop'


def executable(value, names):
    candidates = [value] if value else [shutil.which(name) for name in names]
    for candidate in candidates:
        if candidate:
            path = Path(candidate).expanduser().absolute()
            if path.is_file() and os.access(path, os.X_OK):
                return path
    raise ValueError('Executable not found; specify a full path: ' + ', '.join(names))


def desktop_value(value):
    return str(value).replace('\\', '\\\\').replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t')


def desktop_argument(value):
    # Exec has both desktop string escaping and command argument quoting.
    value = str(value).replace('%', '%%')
    for char in ('\\', '"', '`', '$'):
        value = value.replace(char, '\\' + char)
    return desktop_value('"' + value + '"')


def desktop_entry(python, install):
    if '=' in str(python):
        raise ValueError('Desktop Exec executable path cannot contain =')
    command = ' '.join(desktop_argument(arg) for arg in (python, install / 'autosync.py', '--launch'))
    return ('[Desktop Entry]\nType=Application\nName=T3 Code (Auto Sync)\n'
            'Comment=Refresh completed Codex chats before starting T3 Code\n'
            'Exec=' + command + '\nTerminal=false\nCategories=Development;\n'
            'X-T3Code-AutoSync-InstallDir=' + desktop_value(install) + '\n')


def uninstall(install, preview):
    config = json.loads((install / 'config.json').read_text(encoding='utf-8'))
    marker = 'X-T3Code-AutoSync-InstallDir=' + desktop_value(install)
    shortcuts = [Path(p) for p in config.get('linux_shortcuts', [])]
    removed = []
    for path in shortcuts:
        if path.is_file() and marker in path.read_text(encoding='utf-8').splitlines():
            removed.append(str(path))
            if not preview:
                path.unlink()
    if not preview:
        # Explicit program allowlist only: never recursively delete an install directory.
        for name in list(FILES.values()) + ['config.json']:
            (install / name).unlink(missing_ok=True)
        for path in (install / 'docs', install / 'licenses', install):
            try:
                path.rmdir()
            except OSError:
                pass
    return {'uninstalled': str(install), 'preview': preview, 'shortcuts': removed,
            'preserved': 'All Codex/T3 data, sync backups, logs and caches'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--t3-exe', help='T3 AppImage, desktop executable or standalone t3 binary')
    parser.add_argument('--t3-arg', action='append', default=[], help='Repeat for each argument; use --t3-arg=--flag')
    parser.add_argument('--node-exe')
    parser.add_argument('--t3-home', type=Path, default=Path(os.environ.get('T3CODE_HOME', str(Path.home() / '.t3'))))
    parser.add_argument('--codex-home', type=Path, default=Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex'))))
    parser.add_argument('--install-dir', type=Path)
    parser.add_argument('--applications-dir', type=Path, default=Path(os.environ.get('XDG_DATA_HOME', str(Path.home() / '.local/share'))) / 'applications')
    parser.add_argument('--desktop-dir', type=Path, help='Optional desktop folder; original icons are left alone')
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--uninstall', action='store_true')
    args = parser.parse_args(argv)
    try:
        if sys.platform != 'linux' or sys.version_info < (3, 9):
            raise ValueError('Linux and Python 3.9+ are required.')
        os.umask(0o077)
        home, codex = args.t3_home.expanduser().resolve(), args.codex_home.expanduser().resolve()
        install = (args.install_dir or home / 'tools/codex-autosync').expanduser().resolve()
        if args.uninstall:
            result = uninstall(install, args.preview)
        else:
            if any(arg == '--base-dir' or arg.startswith('--base-dir=') for arg in args.t3_arg):
                raise ValueError('Use --t3-home instead of --t3-arg=--base-dir so launch and sync use the same database.')
            t3 = executable(args.t3_exe, ('t3code', 't3-code', 't3'))
            node = executable(args.node_exe, ('node',))
            python = Path(sys.executable).absolute()
            runtime = subprocess.run([str(node), str(ROOT / 'scripts/check-runtime.cjs')],
                capture_output=True, text=True, check=True, env=dict(os.environ, NODE_NO_WARNINGS='1'))
            versions = json.loads(runtime.stdout)
            if tuple(map(int, versions['node'].split('.')[:3])) < (22, 13, 0):
                raise ValueError('Node.js 22.13+ is required.')
            if not (codex / 'state_5.sqlite').is_file():
                raise ValueError('Local Codex history not found; open Codex or set --codex-home.')
            sys.path.insert(0, str(ROOT / 'src'))
            import autosync
            with autosync.readonly(home / 'userdata/statev2.sqlite') as db:
                autosync.verify_schema(db)
            shortcuts = [args.applications_dir.expanduser().resolve() / ENTRY_NAME]
            if args.desktop_dir:
                shortcuts.append(args.desktop_dir.expanduser().resolve() / ENTRY_NAME)
            shortcuts = list(dict.fromkeys(shortcuts))
            config = dict(t3_home=str(home), codex_home=str(codex), t3_exe=str(t3), t3_args=args.t3_arg,
                          node_exe=str(node), state_dir=str(home / 'codex-autosync'),
                          linux_shortcuts=[str(path) for path in shortcuts])
            entry = desktop_entry(python, install)
            if (install / 'config.json').is_file():
                previous = json.loads((install / 'config.json').read_text(encoding='utf-8'))
                if 'auto_archive' in previous:
                    if type(previous['auto_archive']) is not bool:
                        raise ValueError('auto_archive must be true or false.')
                    config['auto_archive'] = previous['auto_archive']
            marker = 'X-T3Code-AutoSync-InstallDir=' + desktop_value(install)
            for path in shortcuts:
                if path.exists() and (path.is_symlink() or marker not in path.read_text(encoding='utf-8').splitlines()):
                    raise ValueError('Refusing to replace an unrelated launcher: ' + str(path))
            for source in FILES:
                if not (ROOT / source).is_file():
                    raise ValueError('Package is incomplete: ' + source)
            if not args.preview:
                install.mkdir(parents=True, exist_ok=True, mode=0o700)
                for source, target in FILES.items():
                    destination = install / target
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    if (ROOT / source).resolve() != destination.resolve():
                        shutil.copyfile(ROOT / source, destination)
                (install / 'config.json').write_text(json.dumps(config, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
                for path in shortcuts:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(entry, encoding='utf-8')
                    path.chmod(0o700)
            result = dict(preview=args.preview, installed=str(install), shortcuts=config['linux_shortcuts'], config=config, runtime=versions)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
