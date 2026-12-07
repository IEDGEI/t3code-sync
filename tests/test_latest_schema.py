"""Migration-130 coverage using an unmodified official schema fingerprint."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import autosync as a
from test_autosync import record, terminal


class LatestSchemaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.database = self.root / 'statev2.sqlite'
        fixture = Path(__file__).with_name('schema_fixture_130.sql')
        subprocess.run(['node', '-e', "const d=new(require('node:sqlite').DatabaseSync)(process.argv[1]);"
            "d.exec(require('node:fs').readFileSync(process.argv[2],'utf8'));d.close();",
            str(self.database), str(fixture)], check=True, capture_output=True)
        self.codex = self.root / 'codex'
        self.codex.mkdir()
        self.project = self.root / 'project'
        with sqlite3.connect(str(self.database), factory=a.ClosingConnection) as db:
            db.execute("INSERT INTO projection_projects(project_id,title,workspace_root,scripts_json,created_at,updated_at) VALUES('project','Test',?,'[]','0','0')", (str(self.project),))
        self.transcript = self.codex / 'chat.jsonl'
        self.transcript.write_text(json.dumps(dict(type='session_meta', payload=dict(id='latest', cwd=str(self.project)))) + '\n', encoding='utf-8')
        self.append_turn('first')
        with sqlite3.connect(str(self.codex / 'state_5.sqlite'), factory=a.ClosingConnection) as db:
            db.execute('CREATE TABLE threads(id TEXT,rollout_path TEXT,cwd TEXT,name TEXT,archived INTEGER)')
            db.execute('INSERT INTO threads VALUES(?,?,?,?,0)', ('latest', str(self.transcript), str(self.project), 'Latest chat'))

    def append_turn(self, marker):
        minute = '00' if marker == 'first' else '10'
        with self.transcript.open('a', encoding='utf-8') as stream:
            for row in [record('user', marker + ' question', '2026-11-20T08:' + minute + ':00.000Z'),
                        record('assistant', marker + ' answer', '2026-11-20T08:' + minute + ':01.000Z'), terminal()]:
                stream.write(json.dumps(row) + '\n')

    def apply(self, plan=None, guard=lambda: False):
        return a.apply_plan(self.database, plan or a.build_plan(self.database, self.codex),
                            self.root / 'backups', guard)

    def test_import_append_counts_search_backup_and_idempotence(self):
        original = self.transcript.read_bytes()
        backup = self.apply()
        self.assertEqual(self.transcript.read_bytes(), original)
        with a.readonly(Path(backup)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM orchestration_events').fetchone()[0], 0)
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        self.append_turn('second')
        self.assertEqual(a.build_plan(self.database, self.codex)['messages'], 2)
        self.apply()
        self.assertEqual(a.build_plan(self.database, self.codex)['events'], [])
        with a.readonly(self.database) as db:
            self.assertEqual(a.verify_schema(db)['migration'], 130)
            for table in ('turn_item', 'thread_item'):
                self.assertEqual(db.execute('SELECT item_count FROM orchestration_v2_projection_' + table + '_counts').fetchone()[0], 4)
            self.assertEqual(db.execute('SELECT SUM(inline_work_output) FROM orchestration_v2_projection_turn_items').fetchone()[0], 0)
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        result = subprocess.run(['node', '-e', "const d=new(require('node:sqlite').DatabaseSync)(process.argv[1]);"
            "console.log(d.prepare(\"SELECT count(*) n FROM orchestration_v2_message_search WHERE text MATCH 'second'\").get().n);d.close();",
            str(self.database)], check=True, capture_output=True, text=True)
        self.assertEqual(result.stdout.strip(), '2')

    def test_missing_count_trigger_refuses_without_writes(self):
        plan = a.build_plan(self.database, self.codex)
        with sqlite3.connect(str(self.database), factory=a.ClosingConnection) as db:
            db.execute('DROP TRIGGER orchestration_v2_turn_item_counts_insert')
        with self.assertRaisesRegex(a.SyncError, 'trigger is missing'):
            self.apply(plan)
        with a.readonly(self.database) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM orchestration_events').fetchone()[0], 0)

    def test_future_migration_is_refused(self):
        with sqlite3.connect(str(self.database), factory=a.ClosingConnection) as db:
            db.execute('UPDATE effect_sql_migrations SET migration_id=131')
        with self.assertRaisesRegex(a.SyncError, 'migration 131'):
            a.build_plan(self.database, self.codex)

    def test_rollback_includes_derived_counts_and_search(self):
        calls = iter([False, True])
        with self.assertRaises(a.SyncError):
            self.apply(guard=lambda: next(calls))
        with a.readonly(self.database) as db:
            for table in ('orchestration_events', 'orchestration_v2_projection_turn_item_counts',
                          'orchestration_v2_projection_thread_item_counts'):
                self.assertEqual(db.execute('SELECT COUNT(*) FROM ' + table).fetchone()[0], 0)

    def test_worker_rechecks_triggers_inside_transaction(self):
        with a.readonly(self.database) as db:
            compatibility = a.verify_schema(db)
        plan = a.build_plan(self.database, self.codex)
        with sqlite3.connect(str(self.database), factory=a.ClosingConnection) as db:
            db.execute('DROP TRIGGER orchestration_v2_message_search_insert')
        writer = Path(a.__file__).with_name('writer.cjs')
        result = subprocess.run(['node', str(writer), str(self.database)],
            input=json.dumps(dict(compatibility, plan=plan)) + '\n',
            text=True, encoding='utf-8', capture_output=True, timeout=10)
        self.assertIn('trigger is missing', result.stdout)
        with a.readonly(self.database) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM orchestration_events').fetchone()[0], 0)
