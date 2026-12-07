"""Native Mac tests use temporary bundles and synthetic chats only."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts'))
import autosync as a
import macos
import build_package
import install_macos as installer
import test_autosync


class MacPackageTests(unittest.TestCase):
    def test_public_files_checksums_and_executable_command(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in build_package.MACOS_FILES:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'public\n')
            (root / 'config.json').write_text('private')
            with patch.object(build_package, 'ROOT', root):
                archive = build_package.build('macos')
            with zipfile.ZipFile(archive) as package:
                self.assertEqual(len(package.namelist()), len(build_package.MACOS_FILES) + 1)
                prefix = build_package.MACOS_FOLDER + '/'
                command = package.getinfo(prefix + 'Install.command')
                self.assertEqual(command.external_attr >> 16 & 0o777, 0o755)
                for row in package.read(prefix + 'SHA256SUMS.txt').decode().splitlines():
                    digest, name = row.split('  ', 1)
                    self.assertEqual(hashlib.sha256(package.read(prefix + name)).hexdigest(), digest)
                self.assertFalse(any('config.json' in name or '.sqlite' in name for name in package.namelist()))


class MacInstallSafetyTests(unittest.TestCase):
    def test_unrelated_existing_program_files_are_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temporary:
            install = Path(temporary)
            readme = install / 'README.md'
            readme.write_text('user file')
            with self.assertRaisesRegex(ValueError, 'dedicated empty'):
                installer.inspect_install(install)
            self.assertEqual(readme.read_text(), 'user file')

    def test_failed_bundle_replacement_restores_previous_launcher(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            install = root / 'installed'
            app = root / installer.APP_NAME
            marker = app / installer.MARKER
            marker.parent.mkdir(parents=True)
            marker.write_text(json.dumps({'install_dir':str(install)}))
            staged = root / 'staging' / installer.APP_NAME
            staged.mkdir(parents=True)
            rename = Path.rename

            def fail_new_bundle(path, target):
                if path == staged:
                    raise OSError('simulated placement failure')
                return rename(path, target)

            with patch.object(Path, 'rename', fail_new_bundle):
                with self.assertRaisesRegex(OSError, 'placement failure'):
                    installer.replace_app(staged, app, install)
            self.assertTrue(installer.owned(app, install))
            self.assertTrue(staged.exists())


@unittest.skipUnless(sys.platform == 'darwin', 'Native macOS process checks')
class MacProcessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.home = self.root / 'home'
        (self.home / 'userdata').mkdir(parents=True)
        self.exe = self.root / 'Fake T3.app/Contents/MacOS/private-sleep'
        self.exe.parent.mkdir(parents=True)
        shutil.copyfile('/bin/sleep', self.exe)
        self.exe.chmod(0o700)

    def tearDown(self):
        self.temp.cleanup()

    @contextlib.contextmanager
    def child(self, code, *args):
        process = subprocess.Popen([sys.executable, '-u', '-c', code, *map(str, args)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            self.assertEqual(process.stdout.readline().strip(), 'ready')
            yield process
        finally:
            process.terminate()
            process.communicate(timeout=10)

    def test_detect_app_executable_and_bundle_helper(self):
        for path in (self.exe, self.exe.parents[1] / 'Frameworks/Helper.app/Contents/MacOS/helper'):
            if path != self.exe:
                path.parent.mkdir(parents=True)
                shutil.copyfile('/bin/sleep', path)
                path.chmod(0o700)
            process = subprocess.Popen([str(path), '30'])
            try:
                time.sleep(0.1)
                self.assertTrue(a.t3_running(self.home, self.exe))
            finally:
                process.terminate()
                process.wait(timeout=10)

    def test_database_holder_and_unrelated_process(self):
        code = 'import sys,time;f=open(sys.argv[1],"wb");print("ready",flush=True);time.sleep(30)'
        with self.child(code, self.home / 'userdata/statev2.sqlite'):
            self.assertTrue(a.t3_running(self.home, self.exe))
        with self.child('import time;print("ready",flush=True);time.sleep(30)'):
            self.assertFalse(a.t3_running(self.home, self.exe))

    def test_stale_malformed_ambiguous_runtime_and_inspection_failure(self):
        runtime = self.home / 'userdata/server-runtime.json'
        runtime.write_text('{"pid":2147483647}')
        self.assertFalse(a.t3_running(self.home, self.exe))
        runtime.write_text('{bad')
        with self.assertRaises(a.SyncError):
            a.t3_running(self.home, self.exe)
        node = subprocess.Popen(['node', '-e', 'setTimeout(()=>{},30000)'])
        try:
            time.sleep(0.1)
            runtime.write_text(json.dumps({'pid':node.pid}))
            with self.assertRaisesRegex(a.SyncError, 'ambiguous'):
                a.t3_running(self.home, self.exe)
        finally:
            node.terminate()
            node.wait(timeout=10)
        runtime.unlink()
        with patch.object(macos, 'command', side_effect=PermissionError('restricted')):
            with self.assertRaisesRegex(a.SyncError, 'refusing to write'):
                a.t3_running(self.home, self.exe)

    def test_cross_process_lock_and_release(self):
        code = ('import sys,time;sys.path.insert(0,sys.argv[1]);import autosync;'
                'guard=autosync.launch_lock(__import__("pathlib").Path(sys.argv[2]));'
                'guard.__enter__();print("ready",flush=True);time.sleep(30)')
        lock = self.root / 'launch.lock'
        with self.child(code, ROOT / 'src', lock):
            with self.assertRaises(a.SyncError):
                with a.launch_lock(lock):
                    pass
        with a.launch_lock(lock):
            pass


@unittest.skipUnless(sys.platform == 'darwin', 'Native macOS installer and AppleScript app')
class MacInstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve() / '한글 "quote" \'single $cash `tick` \\slash'
        self.source = self.root / 'source'
        self.home, self.codex = self.root / 'T3 data', self.root / 'Codex data'
        self.install = self.root / 'installed'
        self.applications, self.desktop = self.root / 'applications', self.root / 'desktop'
        self.bundle = self.root / 'Renamed T3.app'
        self.exe = self.bundle / 'Contents/MacOS/custom-executable'
        self.exe.parent.mkdir(parents=True)
        shutil.copyfile('/usr/bin/true', self.exe)
        self.exe.chmod(0o700)
        with (self.bundle / 'Contents/Info.plist').open('wb') as handle:
            plistlib.dump({'CFBundleExecutable':self.exe.name}, handle)
        self.db = self.home / 'userdata/statev2.sqlite'
        self.db.parent.mkdir(parents=True)
        self.codex.mkdir()
        for name in build_package.MACOS_FILES:
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, path)
        subprocess.run(['node', '-e', "new(require('node:sqlite').DatabaseSync)(process.argv[1]).exec(require('node:fs').readFileSync(process.argv[2],'utf8'))",
            str(self.db), str(ROOT / 'tests/schema_fixture.sql')], check=True, capture_output=True)
        with a.readonly(self.db) as db:
            digest = a.schema_digest(db)
        source = self.source / 'src/autosync.py'
        source.write_text(re.sub(r'SUPPORTED_SCHEMA = "[0-9a-f]+"', 'SUPPORTED_SCHEMA = "' + digest + '"', source.read_text()), encoding='utf-8')
        with sqlite3.connect(str(self.codex / 'state_5.sqlite'), factory=a.ClosingConnection) as db:
            db.execute('CREATE TABLE threads(id TEXT,rollout_path TEXT,cwd TEXT,name TEXT,archived INTEGER)')

    def tearDown(self):
        self.temp.cleanup()

    def call(self, *extra):
        command = self.source / 'Install.command'
        if not command.exists():
            command = self.source / 'scripts/Install.command'
        return subprocess.run(['/bin/sh', str(command), '--t3-app', str(self.bundle),
            '--t3-home', str(self.home), '--codex-home', str(self.codex), '--install-dir', str(self.install),
            '--applications-dir', str(self.applications), '--desktop-dir', str(self.desktop), *extra],
            capture_output=True, text=True, timeout=60, env=dict(os.environ, PYTHON=sys.executable))

    def ok(self, result):
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        return json.loads(result.stdout)

    def test_preview_and_unsupported_schema_do_not_write(self):
        before = self.db.read_bytes()
        self.assertTrue(self.ok(self.call('--preview'))['preview'])
        self.assertFalse(self.install.exists())
        self.assertFalse(self.applications.exists())
        self.assertEqual(self.db.read_bytes(), before)
        with sqlite3.connect(str(self.db), factory=a.ClosingConnection) as db:
            db.execute('UPDATE effect_sql_migrations SET migration_id=82')
        self.assertNotEqual(self.call().returncode, 0)
        self.assertFalse(self.install.exists())

    def test_extracted_zip_install_upgrade_uninstall_and_signature(self):
        with patch.object(build_package, 'ROOT', self.source):
            archive = build_package.build('macos')
        extracted = self.root / 'extracted'
        subprocess.run(['/usr/bin/ditto', '-x', '-k', str(archive), str(extracted)], check=True)
        self.source = extracted / build_package.MACOS_FOLDER
        self.assertTrue(os.access(self.source / 'Install.command', os.X_OK))
        before = self.db.read_bytes()
        result = self.ok(self.call())
        self.assertEqual(Path(result['config']['t3_exe']), self.exe)
        app = self.applications / installer.APP_NAME
        self.assertEqual((self.desktop / installer.APP_NAME).resolve(), app)
        self.assertEqual((self.install / 'config.json').stat().st_mode & 0o777, 0o600)
        subprocess.run(['/usr/bin/codesign', '--verify', '--deep', '--strict', str(app)], check=True)
        config = json.loads((self.install / 'config.json').read_text())
        config['auto_archive'] = False
        (self.install / 'config.json').write_text(json.dumps(config))
        self.ok(self.call())
        self.assertIs(json.loads((self.install / 'config.json').read_text())['auto_archive'], False)
        keep = self.home / 'codex-autosync/backups/keep.sqlite'
        keep.parent.mkdir(parents=True)
        keep.write_bytes(b'private backup')
        self.ok(self.call('--uninstall', '--preview'))
        self.assertTrue(app.exists())
        self.ok(self.call('--uninstall'))
        self.assertFalse(app.exists())
        self.assertFalse((self.desktop / installer.APP_NAME).is_symlink())
        self.assertEqual(keep.read_bytes(), b'private backup')
        self.assertEqual(self.db.read_bytes(), before)

    def test_unrelated_app_and_desktop_are_preserved(self):
        self.desktop.mkdir()
        item = self.desktop / installer.APP_NAME
        item.write_text('unrelated')
        self.assertNotEqual(self.call().returncode, 0)
        self.assertEqual(item.read_text(), 'unrelated')
        self.assertFalse(self.install.exists())
        item.unlink()
        self.applications.mkdir()
        app = self.applications / installer.APP_NAME
        app.mkdir()
        self.assertNotEqual(self.call().returncode, 0)
        self.assertTrue(app.is_dir())

    def test_install_and_uninstall_refuse_while_sync_holds_the_lock(self):
        lock = self.home / 'codex-autosync/launch.lock'
        with a.launch_lock(lock):
            result = self.call()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('busy', result.stderr)
            self.assertFalse(self.install.exists())
        self.ok(self.call())
        config = (self.install / 'config.json').read_bytes()
        with a.launch_lock(lock):
            self.assertNotEqual(self.call('--uninstall').returncode, 0)
        self.assertEqual((self.install / 'config.json').read_bytes(), config)
        self.assertTrue((self.applications / installer.APP_NAME).exists())

    def test_symlinks_cannot_overwrite_or_remove_external_files(self):
        external = self.root / 'user-readme.md'
        external.write_text('keep this')
        self.install.mkdir()
        link = self.install / 'README.md'
        link.symlink_to(external)
        self.assertNotEqual(self.call().returncode, 0)
        self.assertEqual(external.read_text(), 'keep this')
        link.unlink()
        self.ok(self.call())
        (self.install / 'docs/MACOS.md').unlink()
        (self.install / 'docs/MACOS.md').symlink_to(external)
        self.assertNotEqual(self.call('--uninstall').returncode, 0)
        self.assertEqual(external.read_text(), 'keep this')
        self.assertTrue((self.applications / installer.APP_NAME).exists())

    def test_original_t3_bundle_cannot_be_an_installation_target(self):
        result = self.call('--install-dir', str(self.bundle / 'Contents/Resources/autosync'))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('original T3 application', result.stderr)
        self.assertFalse((self.bundle / 'Contents/Resources').exists())

    def test_generated_app_runs_sync_and_launches_with_environment(self):
        project = self.root / 'Project'
        with sqlite3.connect(str(self.db), factory=a.ClosingConnection) as db:
            db.execute("INSERT INTO orchestration_v2_projection_metadata VALUES ('thread-projections',2,0,'2026-11-20T00:00:00.000Z')")
            db.execute("INSERT INTO projection_projects(project_id,title,workspace_root,scripts_json,created_at,updated_at) VALUES ('project','Mac',?,'[]','0','0')", (str(project),))
        transcript = self.codex / 'chat.jsonl'
        records = [{'type':'session_meta', 'payload':{'id':'mac-chat'}},
                   test_autosync.record('user','Mac question','2026-11-20T08:00:00.000Z'),
                   test_autosync.record('assistant','Mac answer','2026-11-20T08:01:00.000Z'), test_autosync.terminal()]
        transcript.write_text(''.join(json.dumps(row) + '\n' for row in records))
        with sqlite3.connect(str(self.codex / 'state_5.sqlite'), factory=a.ClosingConnection) as db:
            db.execute('INSERT INTO threads VALUES (?,?,?,?,0)', ('mac-chat',str(transcript),str(project),'Mac test'))
        marker = self.root / 'launched.txt'
        # Script executable inside the fake bundle only captures the launch environment.
        self.exe.write_text('#!/bin/sh\nprintf %s "$T3CODE_HOME" > ' + __import__('shlex').quote(str(marker)) + '\n')
        self.ok(self.call())
        app = self.applications / installer.APP_NAME
        # Exercise the compiled native AppleScript app, including both quoting layers.
        process = subprocess.run(['/usr/bin/open', '-W', '-n', str(app)], capture_output=True, text=True, timeout=45)
        self.assertEqual(process.returncode, 0, process.stderr)
        deadline = time.monotonic() + 10
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        self.assertEqual(marker.read_text(), str(self.home))
        report = json.loads((self.home / 'codex-autosync/last-sync.json').read_text())
        self.assertEqual(report['status'], 'synced', report)
        self.assertEqual(report['messages'], 2)
        second = subprocess.run([sys.executable, str(self.install / 'autosync.py'), '--apply'], capture_output=True, text=True, timeout=60)
        self.assertEqual(json.loads(second.stdout)['status'], 'up_to_date', second.stdout)
        with a.readonly(self.db) as db:
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
