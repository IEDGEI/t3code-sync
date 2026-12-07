"""Build Windows, Linux and macOS packages from explicit public-file allowlists."""
import argparse
import hashlib
import io
from pathlib import Path
import sys
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LIVE_FILES = ('scripts/Enable-Live.cmd', 'scripts/Disable-Live.cmd', 'scripts/live.ps1',
    'scripts/live_setup.py', 'src/live_worker.py', 'src/live_server.mjs', 'src/live_runtime.py',
    'src/live_host.py', 'docs/LIVE-SYNC.md')
FILES = (
    'scripts/Install.cmd', 'scripts/install.ps1', 'scripts/shortcut.ps1',
    'scripts/check-runtime.cjs', 'src/autosync.py', 'src/transcripts.py', 'src/writer.cjs',
    'README.md', 'README.ko.md', 'LICENSE', 'licenses/T3-CODE-MIT.txt',
    'docs/THIRD_PARTY_NOTICES.md', 'docs/RECOVERY.md', 'docs/CONTRIBUTING.md',
    'docs/github.md', 'docs/LINUX.md', 'docs/MACOS.md', 'docs/VERIFICATION.md',
) + LIVE_FILES
FOLDER = 'T3-Codex-AutoSync-Windows'
LINUX_FOLDER = 'T3-Codex-AutoSync-Linux'
MACOS_FOLDER = 'T3-Codex-AutoSync-macOS'
LINUX_FILES = tuple(name for name in FILES if name not in LIVE_FILES + (
    'scripts/Install.cmd', 'scripts/install.ps1', 'scripts/shortcut.ps1')) + (
    'scripts/Install.sh', 'scripts/install_linux.py')
MACOS_FILES = tuple(name for name in FILES if name not in LIVE_FILES + (
    'scripts/Install.cmd', 'scripts/install.ps1', 'scripts/shortcut.ps1')) + (
    'scripts/Install.command', 'scripts/install_macos.py', 'src/macos.py')


def package_name(name):
    # Keep one double-click installer at the top of the extracted ZIP.
    return Path(name).name if name in ('scripts/Install.cmd','scripts/Enable-Live.cmd','scripts/Disable-Live.cmd') else name


def build(platform='windows'):
    if platform not in ('windows', 'linux', 'macos'):
        raise ValueError('Unknown package platform')
    linux = platform == 'linux'
    folder, files = {'windows': (FOLDER, FILES), 'linux': (LINUX_FOLDER, LINUX_FILES),
                     'macos': (MACOS_FOLDER, MACOS_FILES)}[platform]
    output = ROOT / 'dist' / (folder + ('.tar.gz' if linux else '.zip'))
    output.parent.mkdir(exist_ok=True)
    temporary = output.with_name(output.name + '.tmp')
    checksums = []
    entries = {}
    for name in files:
        path = ROOT / name
        if not path.is_file() or path.is_symlink():
            raise ValueError('Required package file is missing: ' + name)
        data = path.read_bytes()
        target = Path(name).name if name in ('scripts/Install.sh', 'scripts/Install.command') else package_name(name)
        if target.endswith('.cmd'):
            data = data.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        if target in ('Install.sh', 'Install.command'):
            data = data.replace(b'\r\n', b'\n')
        entries[folder + '/' + target] = data
        checksums.append(hashlib.sha256(data).hexdigest() + '  ' + target)
    entries[folder + '/SHA256SUMS.txt'] = ('\n'.join(checksums) + '\n').encode()
    for name in entries:
        assert not name.endswith(('.sqlite', '.db', '.log', 'config.json'))
    if linux:
        with tarfile.open(temporary, 'w:gz') as archive:
            for name, data in entries.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                info.mode = 0o755 if name.endswith('/Install.sh') else 0o644
                archive.addfile(info, io.BytesIO(data))
        with tarfile.open(temporary) as archive:
            assert set(archive.getnames()) == set(entries)
    else:
        with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in entries.items():
                info = zipfile.ZipInfo(name)
                info.create_system = 3
                info.external_attr = (0o100755 if name.endswith('/Install.command') else 0o100644) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, data)
        with zipfile.ZipFile(temporary) as archive:
            assert archive.testzip() is None
            assert set(archive.namelist()) == set(entries)
    temporary.replace(output)
    checksum = hashlib.sha256(output.read_bytes()).hexdigest()
    artifacts = [output.parent / (FOLDER + '.zip'), output.parent / (LINUX_FOLDER + '.tar.gz'),
                 output.parent / (MACOS_FOLDER + '.zip')]
    (output.parent / 'SHA256SUMS.txt').write_text(''.join(
        hashlib.sha256(path.read_bytes()).hexdigest() + '  ' + path.name + '\n'
        for path in artifacts if path.is_file()), encoding='utf-8')
    # A redirected English Windows console may not represent a Unicode path.
    encoding = sys.stdout.encoding or 'utf-8'
    print(str(output).encode(encoding, errors='backslashreplace').decode(encoding))
    print('Files:', len(files) + 1)
    print('Bytes:', output.stat().st_size)
    print('SHA256:', checksum)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--platform', choices=('windows', 'linux', 'macos', 'all'), default='windows')
    args = parser.parse_args()
    for platform in ('windows', 'linux', 'macos') if args.platform == 'all' else (args.platform,):
        build(platform)
