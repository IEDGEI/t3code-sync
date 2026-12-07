"""Live plans must be read-only, bounded, and retain offline reconciliation rules."""
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import unittest
from unittest.mock import patch

import test_latest_schema as fixtures
from test_autosync import record, terminal
import live_worker
import live_runtime

a = fixtures.a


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
