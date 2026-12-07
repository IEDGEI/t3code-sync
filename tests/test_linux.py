"""Linux guards and installer checks use only disposable synthetic data."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts'))
import autosync as a
import build_package
import install_linux
import test_autosync


class PosixPathTests(unittest.TestCase):
    def test_case_and_literal_backslashes_are_preserved(self):
        self.assertNotEqual(a.normalize_project_path('/home/user/App'), a.normalize_project_path('/home/user/app'))
        self.assertNotEqual(a.normalize_project_path('/home/a\\b'), a.normalize_project_path('/home/a/b'))
        self.assertEqual(a.normalize_project_path('/home/user/../한글 경로/'), '/home/한글 경로')
        self.assertEqual(a.normalize_project_path('/'), '/')
        self.assertEqual(a.normalize_project_path(''), '')

    def test_case_sensitive_project_selection(self):
        projects = [{'workspace_root': '/work/App', 'id': 'upper'}, {'workspace_root': '/work/app', 'id': 'lower'}]
        self.assertEqual(a.matching_project({'cwd': '/work/App'}, projects, {})['id'], 'upper')

    def test_desktop_quoting(self):
        self.assertEqual(install_linux.desktop_argument('/a b/한글%f'), '"/a b/한글%%f"')
        self.assertEqual(install_linux.desktop_argument('a$b'), '"a\\\\$b"')
        self.assertEqual(install_linux.desktop_argument('a"b'), '"a\\\\"b"')
        self.assertEqual(install_linux.desktop_argument('a\\b'), '"a\\\\\\\\b"')
        with self.assertRaises(ValueError):
            install_linux.desktop_entry(Path('/bad=path/python'), Path('/install'))


@unittest.skipUnless(sys.platform == 'linux', 'Linux process and lock integration')
class LinuxProcessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.home = self.root / 'home'
        (self.home / 'userdata').mkdir(parents=True)
        self.exe = self.root / 'T3 AppImage'
        shutil.copyfile('/bin/sleep', self.exe)
        self.exe.chmod(0o700)

    def tearDown(self):
        self.temp.cleanup()

    @contextlib.contextmanager
    def child(self, code, *args, env=None):
        process = subprocess.Popen([sys.executable, '-u', '-c', code, *map(str, args)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        try:
            self.assertEqual(process.stdout.readline().strip(), 'ready')
            yield process
        finally:
            process.terminate()
            process.communicate(timeout=5)

    def runtime(self, pid):
        (self.home / 'userdata/server-runtime.json').write_text(json.dumps({'pid':pid}), encoding='utf-8')

    def test_selected_executable_is_detected(self):
        process = subprocess.Popen([str(self.exe), '30'])
        try:
            self.assertTrue(a.t3_running(self.home, self.exe))
        finally:
            process.terminate()
            process.wait(timeout=5)

    def test_background_database_holder_is_detected_without_runtime_file(self):
        code = 'import sys,time; f=open(sys.argv[1],"wb"); print("ready",flush=True); time.sleep(30)'
        with self.child(code, self.home / 'userdata/statev2.sqlite'):
            self.assertTrue(a.t3_running(self.home, self.exe))

    def test_appimage_environment_is_detected(self):
        with self.child('import time; print("ready",flush=True); time.sleep(30)', env=dict(os.environ, APPIMAGE=str(self.exe))):
            self.assertTrue(a.t3_running(self.home, self.exe))

    def test_stale_pid_and_unrelated_process_are_ignored(self):
        self.runtime(2147483647)
        self.assertFalse(a.t3_running(self.home, self.exe))
        with self.child('import time; print("ready",flush=True); time.sleep(30)') as process:
            self.runtime(process.pid)
            self.assertFalse(a.t3_running(self.home, self.exe))

    def test_ambiguous_runtime_pid_blocks_writes(self):
        process = subprocess.Popen(['node', '-e', 'console.log("ready"); setInterval(()=>{},1000)'],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            self.assertEqual(process.stdout.readline().strip(), 'ready')
            self.runtime(process.pid)
            with self.assertRaisesRegex(a.SyncError, 'ambiguous'):
                a.t3_running(self.home, self.exe)
        finally:
            process.terminate()
            process.communicate(timeout=5)

    def test_invalid_runtime_and_unreadable_inventory_fail_closed(self):
        self.runtime(True)
        with self.assertRaises(a.SyncError):
            a.t3_running(self.home, self.exe)
        (self.home / 'userdata/server-runtime.json').unlink()
        with patch.object(a.os, 'readlink', side_effect=PermissionError('restricted')):
            with self.assertRaisesRegex(a.SyncError, 'Cannot inspect'):
                a.t3_running(self.home, self.exe)
        with self.assertRaises(a.SyncError):
            a._linux_running(self.home, self.exe, self.root / 'missing-proc')

    def test_lock_excludes_second_process_and_releases_on_exception(self):
        lock = self.root / 'launch.lock'
        code = ('import sys,time;sys.path.insert(0,sys.argv[1]);import autosync;'
                'guard=autosync.launch_lock(__import__("pathlib").Path(sys.argv[2]));'
                'guard.__enter__();print("ready",flush=True);time.sleep(30)')
        with self.child(code, ROOT / 'src', lock):
            with self.assertRaisesRegex(a.SyncError, 'already running'):
                with a.launch_lock(lock):
                    pass
        with self.assertRaises(ValueError):
            with a.launch_lock(lock):
                raise ValueError('test')
        with a.launch_lock(lock):
            pass


@unittest.skipUnless(sys.platform == 'linux', 'Linux installer')
class LinuxInstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / '한글 경로 %f $cash'
        self.source = self.root / 'source'
        self.home = self.root / 'T3 data'
        self.codex = self.root / 'Codex data'
        self.install = self.root / 'installed'
        self.applications = self.root / 'applications'
        self.exe = self.root / 'T3 app'
        self.db = self.home / 'userdata/statev2.sqlite'
        self.db.parent.mkdir(parents=True)
        self.codex.mkdir()
        shutil.copyfile('/bin/true', self.exe)
        self.exe.chmod(0o700)
        for name in build_package.LINUX_FILES:
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, path)
        subprocess.run(['node', '--disable-warning=ExperimentalWarning', '-e',
            "new(require('node:sqlite').DatabaseSync)(process.argv[1]).exec(require('node:fs').readFileSync(process.argv[2],'utf8'))",
            str(self.db), str(ROOT / 'tests/schema_fixture.sql')], check=True, capture_output=True)
        with a.readonly(self.db) as db:
            digest = a.schema_digest(db)
        source = self.source / 'src/autosync.py'
        source.write_text(re.sub(r'SUPPORTED_SCHEMA = "[0-9a-f]+"', 'SUPPORTED_SCHEMA = "' + digest + '"',
            source.read_text(encoding='utf-8')), encoding='utf-8')
        with sqlite3.connect(str(self.codex / 'state_5.sqlite'), factory=a.ClosingConnection) as db:
            db.execute('CREATE TABLE threads(id TEXT,rollout_path TEXT,cwd TEXT,name TEXT,archived INTEGER)')

    def tearDown(self):
        self.temp.cleanup()

    def call(self, *extra):
        launcher = self.source / 'Install.sh'
        if not launcher.exists():
            launcher = self.source / 'scripts/Install.sh'
        return subprocess.run(['sh', str(launcher), '--t3-home', str(self.home), '--codex-home', str(self.codex),
            '--t3-exe', str(self.exe), '--install-dir', str(self.install),
            '--applications-dir', str(self.applications), *extra], capture_output=True, text=True, timeout=30,
            env=dict(os.environ, PYTHON=sys.executable))

    def assert_ok(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_preview_is_read_only(self):
        before = self.db.read_bytes()
        self.assertTrue(self.assert_ok(self.call('--preview'))['preview'])
        self.assertFalse(self.install.exists())
        self.assertFalse(self.applications.exists())
        self.assertFalse((self.home / 'codex-autosync').exists())
        self.assertEqual(self.db.read_bytes(), before)

    def test_extracted_package_install_upgrade_and_uninstall_preserve_data(self):
        with patch.object(build_package, 'ROOT', self.source):
            archive = build_package.build('linux')
        extracted = self.root / 'extracted'
        with tarfile.open(archive) as package:
            package.extractall(extracted)
        self.source = extracted / build_package.LINUX_FOLDER
        before = self.db.read_bytes()
        self.assert_ok(self.call('--t3-arg=--example', '--t3-arg=value with spaces'))
        config = json.loads((self.install / 'config.json').read_text())
        self.assertEqual(config['t3_args'], ['--example', 'value with spaces'])
        self.assertEqual(Path(config['t3_exe']), self.exe)
        self.assertEqual((self.install / 'config.json').stat().st_mode & 0o777, 0o600)
        config['auto_archive'] = False
        (self.install / 'config.json').write_text(json.dumps(config))
        self.assert_ok(self.call())
        self.assertIs(json.loads((self.install / 'config.json').read_text())['auto_archive'], False)
        keep = self.home / 'codex-autosync/backups/keep.sqlite'
        keep.parent.mkdir(parents=True)
        keep.write_bytes(b'private backup')
        self.assert_ok(self.call('--uninstall', '--preview'))
        self.assertTrue((self.install / 'config.json').exists())
        self.assert_ok(self.call('--uninstall'))
        self.assertFalse((self.install / 'config.json').exists())
        self.assertFalse((self.applications / install_linux.ENTRY_NAME).exists())
        self.assertEqual(keep.read_bytes(), b'private backup')
        self.assertEqual(self.db.read_bytes(), before)

    def test_unsupported_schema_stops_before_writing(self):
        with sqlite3.connect(str(self.db), factory=a.ClosingConnection) as db:
            db.execute('UPDATE effect_sql_migrations SET migration_id=82')
        before = self.db.read_bytes()
        self.assertNotEqual(self.call().returncode, 0)
        self.assertFalse(self.install.exists())
        self.assertFalse(self.applications.exists())
        self.assertEqual(self.db.read_bytes(), before)

    def test_unrelated_launcher_is_preserved(self):
        self.applications.mkdir()
        entry = self.applications / install_linux.ENTRY_NAME
        entry.write_text('unrelated launcher')
        self.assertNotEqual(self.call().returncode, 0)
        self.assertEqual(entry.read_text(), 'unrelated launcher')
        self.assertFalse(self.install.exists())

    def test_conflicting_data_directory_argument_is_rejected(self):
        result = self.call('--t3-arg=--base-dir=/other/data')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('--t3-home', result.stderr)
        self.assertFalse(self.install.exists())

    def test_actual_launcher_syncs_then_starts_with_arguments_and_environment(self):
        project = self.root / 'Project'
        with sqlite3.connect(str(self.db), factory=a.ClosingConnection) as db:
            db.execute("INSERT INTO orchestration_v2_projection_metadata VALUES ('thread-projections',2,0,'2026-11-20T00:00:00.000Z')")
            db.execute("INSERT INTO projection_projects(project_id,title,workspace_root,scripts_json,created_at,updated_at) VALUES ('project','Test',?,'[]','0','0')", (str(project),))
        transcript = self.codex / 'chat.jsonl'
        records = [{'type':'session_meta', 'payload':{'id':'linux-chat'}},
                   test_autosync.record('user','Linux question','2026-11-20T08:00:00.000Z'),
                   test_autosync.record('assistant','Linux answer','2026-11-20T08:01:00.000Z'),
                   test_autosync.terminal()]
        transcript.write_text(''.join(json.dumps(row) + '\n' for row in records))
        with sqlite3.connect(str(self.codex / 'state_5.sqlite'), factory=a.ClosingConnection) as db:
            db.execute('INSERT INTO threads VALUES (?,?,?,?,0)', ('linux-chat',str(transcript),str(project),'Linux test'))
        script = self.root / 'capture app.py'
        result_file = self.root / 'launch result.json'
        script.write_text('import json,os,sys\nfrom pathlib import Path\n'
            'Path(sys.argv[1]).write_text(json.dumps([os.environ["T3CODE_HOME"],sys.argv[2:]]))\n')
        self.exe = Path(sys.executable)
        self.assert_ok(self.call('--t3-arg=' + str(script), '--t3-arg=' + str(result_file), '--t3-arg=한글 argument'))
        # The configured interpreter itself is shared by unrelated Python processes,
        # so use a private executable copy when testing process identity.
        private_python = self.root / 'private python'
        shutil.copyfile(sys.executable, private_python)
        private_python.chmod(0o700)
        config_path = self.install / 'config.json'
        config = json.loads(config_path.read_text())
        config['t3_exe'] = str(private_python)
        config_path.write_text(json.dumps(config))
        process = subprocess.run([sys.executable, str(self.install / 'autosync.py'), '--launch'],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(process.returncode, 0, process.stderr + process.stdout)
        self.assertEqual(json.loads(process.stdout)['status'], 'synced')
        self.assertEqual(json.loads(process.stdout)['messages'], 2)
        import time
        deadline = time.monotonic() + 5
        while not result_file.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(json.loads(result_file.read_text()), [str(self.home), ['한글 argument']])
        second = subprocess.run([sys.executable, str(self.install / 'autosync.py'), '--apply'],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(second.stdout)['status'], 'up_to_date', second.stdout)


class LinuxPackageTests(unittest.TestCase):
    def test_public_archive_permissions_and_checksums(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(build_package, 'ROOT', Path(temp)):
                for name in build_package.LINUX_FILES:
                    target = Path(temp) / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(b'public\r\n')
                (Path(temp) / 'config.json').write_text('private')
                output = build_package.build('linux')
            with tarfile.open(output) as archive:
                prefix = build_package.LINUX_FOLDER + '/'
                self.assertEqual(len(archive.getmembers()), len(build_package.LINUX_FILES) + 1)
                self.assertEqual(archive.getmember(prefix + 'Install.sh').mode, 0o755)
                self.assertEqual(archive.extractfile(prefix + 'Install.sh').read(), b'public\n')
                for line in archive.extractfile(prefix + 'SHA256SUMS.txt').read().decode().splitlines():
                    digest, name = line.split('  ', 1)
                    self.assertEqual(hashlib.sha256(archive.extractfile(prefix + name).read()).hexdigest(), digest)
                self.assertFalse(any(name.endswith('config.json') for name in archive.getnames()))


@unittest.skipUnless(sys.platform == 'linux' and shutil.which('gio'), 'Linux GLib desktop launcher')
class DesktopLaunchTests(unittest.TestCase):
    def test_glib_executes_unicode_and_quoted_paths_without_field_expansion(self):
        import time
        with tempfile.TemporaryDirectory() as temp:
            install = Path(temp) / '한글 %f $cash "quote" `tick` \\slash'
            install.mkdir()
            script = install / 'autosync.py'
            script.write_text('import json,sys\nfrom pathlib import Path\n'
                'Path(__file__).with_name("result.json").write_text(json.dumps(sys.argv[1:]))\n')
            entry = Path(temp) / 'test.desktop'
            entry.write_text(install_linux.desktop_entry(Path(sys.executable), install), encoding='utf-8')
            result = subprocess.run(['gio','launch',str(entry)], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = install / 'result.json'
            deadline = time.monotonic() + 5
            while not output.exists() and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertEqual(json.loads(output.read_text()), ['--launch'])


if __name__ == '__main__':
    unittest.main()
