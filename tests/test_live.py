"""Live plans must be read-only, bounded, and retain offline reconciliation rules."""
import json
import importlib.util
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_latest_schema as fixtures
from test_autosync import record, terminal
import live_worker
import live_runtime
import live_host

a = fixtures.a


class DesktopLifetimeTests(unittest.TestCase):
    def test_default_provider_uses_the_configured_codex_home(self):
        with tempfile.TemporaryDirectory() as root:
            config=dict(t3_home=root,codex_home=str(Path(root)/'separate-codex'),live_port=1234)
            with patch.dict(os.environ,{'CODEX_HOME':'unrelated-home'}):
                env=live_host.environment(config,Path(root)/'config.json')
            self.assertEqual(env['CODEX_HOME'],str(Path(config['codex_home']).resolve()))

    def test_runtime_file_retries_a_short_windows_sharing_lock(self):
        with patch.object(Path, 'read_text', side_effect=[PermissionError('sharing lock'), '{"pid":123}']), \
             patch.object(live_host.time, 'sleep'):
            self.assertEqual(live_host.read_json(Path('runtime.json')), {'pid': 123})

    def test_startup_waits_for_a_window_but_does_not_leave_an_orphan(self):
        monitor = live_host.DesktopLifetime(100)
        self.assertFalse(monitor.should_stop(set(), 189))
        self.assertTrue(monitor.should_stop(set(), 190))

    def test_close_waits_for_last_window_and_ignores_launcher_pid(self):
        monitor = live_host.DesktopLifetime(0)
        self.assertFalse(monitor.should_stop({12, 15}, 1))
        self.assertFalse(monitor.should_stop({15}, 100))
        self.assertFalse(monitor.should_stop(set(), 101))
        self.assertTrue(monitor.should_stop(set(), 104))
        # An active T3 run can defer shutdown; reopening cancels the stop.
        self.assertFalse(monitor.should_stop({22}, 105))
        self.assertFalse(monitor.should_stop(set(), 106))
        self.assertTrue(monitor.should_stop(set(), 109))

    def test_inventory_failure_does_not_mean_desktop_closed(self):
        monitor = live_host.DesktopLifetime(0)
        monitor.should_stop({12}, 1)
        self.assertFalse(monitor.should_stop(set(), 10))
        self.assertFalse(monitor.should_stop(None, 100))
        self.assertFalse(monitor.should_stop(set(), 101))
        self.assertTrue(monitor.should_stop(set(), 104))

    def test_host_defers_closed_window_shutdown_until_t3_work_finishes(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            config = dict(state_dir=folder, t3_home=folder, t3_exe='T3.exe', live_sync=True,
                          live_host_lifetime='desktop', live_port=12345)
            live_host.write_json(state / 'userdata/desktop-settings.json', dict(localEnvironmentEnabled=False))

            class Child:
                pid = 123456
                returncode = None
                def poll(self): return self.returncode
                def terminate(self): self.returncode = 1
                def wait(self, timeout): return self.returncode

            child = Child()
            observations = iter([{77}, set(), set(), set(), set(), set()])
            with patch.object(live_host, 'alive', return_value=False), \
                 patch.object(live_host, 'runtime', return_value={'pid': child.pid}), \
                 patch.object(live_runtime, 'validate', return_value=state / 'server.mjs'), \
                 patch.object(live_host, 'environment', return_value={}), \
                 patch.object(subprocess, 'CREATE_NO_WINDOW', 0, create=True), \
                 patch.object(subprocess, 'Popen', return_value=child), \
                 patch.object(live_host, 'desktop_pids', side_effect=lambda _: next(observations)), \
                 patch.object(live_host.time, 'monotonic', side_effect=range(100)), \
                 patch.object(live_host.time, 'sleep'), \
                 patch.object(live_host, 'busy', side_effect=[True, False]) as active:
                live_host.serve(config, state / 'config.json')
            self.assertEqual(active.call_count, 2)
            self.assertEqual(live_host.read_json(state / 'live-host.json')['reason'], 'desktop_closed')
            self.assertIsNotNone(child.returncode)

    @unittest.skipUnless(sys.platform == 'win32', 'Native Windows window lifetime')
    def test_native_windows_minimize_close_and_hidden_process(self):
        import ctypes
        from ctypes import wintypes as w
        user = ctypes.WinDLL('user32', use_last_error=True)
        user.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
        user.CreateWindowExW.restype = w.HWND
        user.ShowWindow.argtypes = [w.HWND, ctypes.c_int]
        user.DestroyWindow.argtypes = [w.HWND]
        windows = []
        child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'],
                                 creationflags=subprocess.CREATE_NO_WINDOW)
        config = dict(t3_exe=sys.executable)
        try:
            for _ in range(2):
                # Small synthetic windows owned by this test, never a user's T3.
                window = user.CreateWindowExW(0x08000080, 'STATIC', 'T3 lifecycle test',
                    0x10000000, 0, 0, 1, 1, None, None, None, None)
                self.assertTrue(window)
                windows.append(window)
            self.assertIn(os.getpid(), live_host.desktop_pids(config))
            self.assertNotIn(child.pid, live_host.desktop_pids(config))
            user.DestroyWindow(windows.pop())
            self.assertIn(os.getpid(), live_host.desktop_pids(config))
            user.ShowWindow(windows[0], 6)  # Minimized is still open.
            self.assertIn(os.getpid(), live_host.desktop_pids(config))
            user.DestroyWindow(windows.pop())
            self.assertNotIn(os.getpid(), live_host.desktop_pids(config))
        finally:
            for window in windows:
                user.DestroyWindow(window)
            child.terminate()
            child.wait(timeout=10)


class LivePlanTests(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.LatestSchemaTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.f.apply()
        self.home = self.f.root / 't3'
        (self.home / 'userdata').mkdir(parents=True)
        self.database = self.home / 'userdata/statev2.sqlite'
        shutil.copyfile(self.f.database, self.database)
        self.state = self.home / 'codex-autosync'
        self.state.mkdir()
        self.config = dict(t3_home=str(self.home), codex_home=str(self.f.codex), state_dir=str(self.state))

    def test_live_upgrade_preserves_pairing_port_and_prepares_new_defaults_without_activation(self):
        filename = Path(__file__).resolve().parents[1] / 'scripts/live_setup.py'
        spec = importlib.util.spec_from_file_location('live_setup_test', filename)
        setup = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(setup)
        original = self.f.root / 'installed/config.json'
        config = dict(self.config, t3_exe=str(self.f.root / 'T3.exe'))
        live_host.write_json(original, config)
        target = original.parent / 'live-mode/config.json'
        live_host.write_json(target, dict(config, live_port=54976, live_interval_seconds=30))
        baseline = original.read_bytes()
        with patch.object(live_host, 'own_host', return_value=None), \
             patch.object(live_runtime, 'read_module'), patch.object(live_runtime, 'prepare'):
            result = setup.prepare(original)
        saved = live_host.read_json(result)
        self.assertEqual(saved['live_port'], 54976)
        self.assertEqual(saved['live_interval_seconds'], 300)
        self.assertEqual(saved['live_host_lifetime'], 'desktop')
        self.assertEqual(original.read_bytes(), baseline)
        self.assertFalse((self.home / 'userdata/desktop-settings.json').exists())

    def test_completed_append_plan_has_verified_backup_without_database_writes(self):
        before = self.database.read_bytes()
        self.f.append_turn('second')
        plan = live_worker.plan_update(self.config)
        self.assertEqual(plan['messages'], 2)
        self.assertEqual(self.database.read_bytes(), before)
        with a.readonly(Path(plan['backup'])) as db:
            self.assertEqual(a.snapshot_token(db), plan['snapshot'])
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')

    def test_unfinished_tail_does_not_wake_or_import_until_completion(self):
        initial = live_worker.source_stamp(self.config)
        with self.f.transcript.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(record('assistant', 'Unfinished', '2026-11-20T08:20:00Z')) + '\n')
        self.assertEqual(live_worker.source_stamp(self.config), initial)
        self.assertEqual(live_worker.plan_update(self.config)['events'], [])
        with self.f.transcript.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(terminal()) + '\n')
        self.assertNotEqual(live_worker.source_stamp(self.config), initial)
        self.assertEqual(live_worker.plan_update(self.config)['messages'], 1)

    def test_removed_source_still_produces_archive_without_erasing_text(self):
        plan = live_worker.plan_update(self.config)
        a.save_archive_state(self.state / 'archive-state.json', json.loads(plan['archiveStateJson']))
        with sqlite3.connect(str(self.f.codex / 'state_5.sqlite'), factory=a.ClosingConnection) as db:
            db.execute('DELETE FROM threads')
        plan = live_worker.plan_update(self.config)
        self.assertEqual([e['type'] for e in plan['events']], ['thread.archived'])
        with a.readonly(self.database) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_messages').fetchone()[0], 2)

    def test_concurrent_t3_change_cancels_plan_before_any_live_write(self):
        self.f.append_turn('second')
        verify = a.verify_guard
        def change(path, guard):
            with sqlite3.connect(str(self.database), factory=a.ClosingConnection) as db:
                db.execute("UPDATE projection_projects SET title='Changed by T3'")
            return verify(path, guard)
        with patch.object(a, 'verify_guard', side_effect=change):
            with self.assertRaisesRegex(a.SyncError, 'T3 changed'):
                live_worker.plan_update(self.config)
        with a.readonly(self.database) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_messages').fetchone()[0], 2)

    def test_live_millisecond_dates_reconcile_with_codex_dates(self):
        current = [dict(role='assistant', text='one', createdAt='2026-11-20T08:20:00.000Z')]
        source = [dict(role='assistant', text='one', createdAt='2026-11-20T08:20:00Z'),
                  dict(role='assistant', text='two', createdAt='2026-11-20T08:21:00Z')]
        self.assertEqual(a.appended_messages(current, source), source[1:])
        source[0]['createdAt'] = '2026-11-20T08:19:00Z'
        with self.assertRaises(a.SyncError):
            a.appended_messages(current, source)

    def test_unknown_server_archive_fails_without_creating_destination(self):
        install = self.f.root / 'unknown-t3'
        (install / 'resources').mkdir(parents=True)
        binary = install / 'T3.exe'
        binary.write_bytes(b'unknown')
        (install / 'resources/server.asar').write_bytes(b'unknown')
        target = self.f.root / 'runtime'
        with self.assertRaises(Exception):
            live_runtime.prepare(binary, target)
        self.assertFalse(target.exists())

    def test_live_backup_retention_leaves_other_backups_intact(self):
        self.f.append_turn('second')
        self.config['live_backup_count'] = 2
        backups = self.state / 'backups'
        backups.mkdir()
        manual = backups / 'statev2-before-sync-manual.sqlite'
        manual.write_bytes(b'manual recovery backup')
        for _ in range(3):
            live_worker.plan_update(self.config)
        self.assertEqual(len(list(backups.glob('statev2-before-live-*.sqlite'))), 2)
        self.assertEqual(manual.read_bytes(), b'manual recovery backup')

    def test_archive_identity_survives_javascript_integer_precision_boundary(self):
        read = a.read_sources
        identity = 2 ** 60 + 7
        def sources(home):
            values, roots, signature = read(home)
            roots.identity[-1] = identity
            return values, roots, signature
        with patch.object(a, 'read_sources', side_effect=sources):
            plan = live_worker.plan_update(self.config)
        result = subprocess.run(['node','-e',
            "process.stdout.write(JSON.parse(require('node:fs').readFileSync(0,'utf8')).archiveStateJson)"],
            input=json.dumps(plan),capture_output=True,text=True,encoding='utf-8',check=True)
        self.assertEqual(json.loads(result.stdout)['identity'][-1], identity)


if __name__ == '__main__':
    unittest.main()
