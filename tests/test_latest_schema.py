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

    def mutate(self, sql):
        subprocess.run(['node', '-e', "const d=new(require('node:sqlite').DatabaseSync)(process.argv[1]);d.exec(process.argv[2]);d.close();",
                        str(self.database), sql], check=True, capture_output=True)

    def seed_empty_link(self):
        plan = a.build_plan(self.database, self.codex)
        plan['events'] = [e for e in plan['events'] if e['type'] in ('thread.created', 'provider-thread.updated')]
        self.apply(plan)
        self.mutate("""
            DELETE FROM provider_session_runtime;
            UPDATE orchestration_v2_projection_threads SET runtime_mode='approval-required',
              payload_json=json_set(json_remove(payload_json,'$.historyOrigin'),'$.runtimeMode','approval-required');
            UPDATE orchestration_v2_projection_provider_threads SET status='not_loaded',
              payload_json=json_set(payload_json,'$.status','not_loaded');
            UPDATE orchestration_events SET event_id='native:'||event_id,
              payload_json=json_remove(payload_json,'$.historyOrigin');
        """)

    def test_empty_native_import_gets_history_and_keeps_its_identity_and_settings(self):
        self.seed_empty_link()
        original = self.transcript.read_bytes()
        plan = a.build_plan(self.database, self.codex)
        self.assertEqual(plan['threads'][0]['action'], 'hydrate')
        self.assertEqual(plan['messages'], 2)
        self.apply(plan)
        with a.readonly(self.database) as db:
            thread = json.loads(db.execute('SELECT payload_json FROM orchestration_v2_projection_threads').fetchone()[0])
            self.assertEqual(thread['historyOrigin'], 'v1_import')
            self.assertEqual(thread['runtimeMode'], 'approval-required')
            self.assertEqual(db.execute("SELECT count(*) FROM orchestration_events WHERE event_type='thread.created'").fetchone()[0], 1)
            self.assertEqual(db.execute('SELECT status FROM orchestration_v2_projection_provider_threads').fetchone()[0], 'not_loaded')
            self.assertEqual(db.execute('SELECT item_count FROM orchestration_v2_projection_thread_item_counts').fetchone()[0], 2)
            self.assertEqual(db.execute('SELECT count(*) FROM provider_session_runtime').fetchone()[0], 0)
        self.assertEqual(self.transcript.read_bytes(), original)
        self.assertEqual(a.build_plan(self.database, self.codex)['events'], [])
        self.append_turn('second')
        self.assertEqual(a.build_plan(self.database, self.codex)['messages'], 2)
        self.apply()
        self.assertEqual(a.build_plan(self.database, self.codex)['events'], [])

    def test_empty_import_provider_mismatch_active_or_fork_is_not_seeded(self):
        self.seed_empty_link()
        for update, reset in [
            ("json_set(payload_json,'$.nativeThreadRef.nativeId','wrong')", "json_set(payload_json,'$.nativeThreadRef.nativeId','latest')"),
            ("json_set(payload_json,'$.status','running')", "json_set(payload_json,'$.status','not_loaded')"),
        ]:
            self.mutate('UPDATE orchestration_v2_projection_provider_threads SET payload_json=' + update)
            self.assertEqual(a.build_plan(self.database, self.codex)['events'], [])
            self.mutate('UPDATE orchestration_v2_projection_provider_threads SET payload_json=' + reset)
        self.mutate("UPDATE orchestration_v2_projection_threads SET payload_json=json_set(payload_json,'$.lineage.parentThreadId','parent')")
        self.assertEqual(a.build_plan(self.database, self.codex)['events'], [])

    def test_empty_import_with_previous_native_events_is_not_seeded(self):
        self.seed_empty_link()
        self.mutate("""INSERT INTO orchestration_events(event_id,aggregate_kind,stream_id,stream_version,event_type,occurred_at,actor_kind,payload_json,metadata_json,application_event_version)
          SELECT 'native-run','thread',stream_id,10,'run.updated',occurred_at,'server','{}','{}',2 FROM orchestration_events LIMIT 1""")
        self.assertEqual(a.build_plan(self.database, self.codex)['events'], [])

    def test_empty_import_project_mismatch_is_not_seeded(self):
        self.seed_empty_link()
        with sqlite3.connect(str(self.codex / 'state_5.sqlite'), factory=a.ClosingConnection) as db:
            db.execute('UPDATE threads SET cwd=?', (str(self.root / 'other-project'),))
        self.assertEqual(a.build_plan(self.database, self.codex)['events'], [])

    def test_nonempty_native_history_is_not_reclassified(self):
        self.apply()
        self.mutate("UPDATE orchestration_v2_projection_threads SET payload_json=json_remove(payload_json,'$.historyOrigin')")
        plan = a.build_plan(self.database, self.codex)
        self.assertEqual(plan['events'], [])
        self.assertIn('already has activity', plan['threads'][0]['reason'])

    def test_empty_import_rollback_keeps_title_only_link(self):
        self.seed_empty_link()
        states = iter([False, True])
        with self.assertRaises(a.SyncError):
            self.apply(guard=lambda: next(states))
        with a.readonly(self.database) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_messages').fetchone()[0], 0)
            self.assertIsNone(json.loads(db.execute('SELECT payload_json FROM orchestration_v2_projection_threads').fetchone()[0]).get('historyOrigin'))

    def test_large_empty_import_has_omission_notice_and_200_messages(self):
        self.seed_empty_link()
        with self.transcript.open('a', encoding='utf-8') as stream:
            for i in range(220):
                stream.write(json.dumps(record('assistant', 'extra ' + str(i), '2026-12-01T00:00:00.000Z')) + '\n')
            stream.write(json.dumps(terminal()) + '\n')
        plan = a.build_plan(self.database, self.codex)
        self.assertEqual(plan['messages'], 200)
        self.assertEqual(plan['threads'][0]['omittedMessages'], 22)
        self.assertEqual(sum(e['payload'].get('type') == 'system_notice' for e in plan['events']), 1)
        self.apply(plan)
        self.assertEqual(a.build_plan(self.database, self.codex)['events'], [])
