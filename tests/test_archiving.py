import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import unittest

import test_latest_schema as fixtures
a = fixtures.a


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.LatestSchemaTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.database, self.codex, self.root = self.fixture.database, self.fixture.codex, self.fixture.root
        self.index = self.codex / 'state_5.sqlite'
        with sqlite3.connect(str(self.index), factory=a.ClosingConnection) as db:
            db.executescript("CREATE TABLE projects(id TEXT PRIMARY KEY); CREATE TABLE project_roots(project_id TEXT,position INTEGER,path TEXT); ALTER TABLE threads ADD COLUMN project_id TEXT;")
            db.execute("INSERT INTO projects VALUES('codex-project')")
            db.execute("INSERT INTO project_roots VALUES('codex-project',0,?)", (str(self.fixture.project),))
            db.execute("UPDATE threads SET project_id='codex-project'")
        initial = a.build_plan(self.database, self.codex)
        a.apply_plan(self.database, initial, self.root / 'backups', lambda: False)
        self.state = initial['archiveState']

    def plan(self, **kwargs):
        return a.build_plan(self.database, self.codex, archive_state=self.state, **kwargs)

    def remove_source(self, project=False, chat=True):
        with sqlite3.connect(str(self.index), factory=a.ClosingConnection) as db:
            if chat:
                db.execute("DELETE FROM threads WHERE id='latest'")
            if project:
                db.execute("DELETE FROM project_roots WHERE project_id='codex-project'")
                db.execute("DELETE FROM projects WHERE id='codex-project'")
                db.execute("UPDATE threads SET project_id=NULL WHERE project_id='codex-project'")

    def assert_visibility(self, chat_archived, project_archived):
        with a.readonly(self.database) as db:
            t = db.execute("SELECT archived_at,payload_json FROM orchestration_v2_projection_threads WHERE thread_id='import:codex:latest'").fetchone()
            self.assertEqual(bool(t[0]), chat_archived)
            self.assertEqual(bool(json.loads(t[1]).get('archivedAt')), chat_archived)
            self.assertEqual(bool(db.execute("SELECT archived_at FROM projection_projects WHERE project_id='project'").fetchone()[0]), project_archived)
            self.assertEqual(db.execute("SELECT count(*) FROM orchestration_v2_projection_messages WHERE thread_id='import:codex:latest'").fetchone()[0], 2)
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')

    def apply(self, plan):
        return a.apply_plan(self.database, plan, self.root / 'backups', lambda: False)

    def test_deleted_chat_is_archived_preserving_messages_source_and_backup(self):
        original = self.fixture.transcript.read_bytes()
        self.remove_source()
        plan = self.plan()
        self.assertEqual([e['type'] for e in plan['events']], ['thread.archived'])
        backup = self.apply(plan)
        self.assert_visibility(True, False)
        self.assertEqual(self.fixture.transcript.read_bytes(), original)
        with a.readonly(Path(backup)) as db:
            self.assertIsNone(db.execute('SELECT archived_at FROM orchestration_v2_projection_threads').fetchone()[0])
        self.assertEqual(self.plan()['events'], [])
        result = subprocess.run(['node','-e',"const d=new(require('node:sqlite').DatabaseSync)(process.argv[1]);console.log(d.prepare('SELECT count(*) n FROM orchestration_v2_message_search').get().n);d.close();",str(self.database)],capture_output=True,text=True,check=True)
        self.assertEqual(result.stdout.strip(), '0')

    def test_deleted_project_and_chat_are_archived_with_canonical_project_event(self):
        self.remove_source(project=True)
        plan = self.plan()
        self.assertEqual([e['type'] for e in plan['events']], ['thread.archived', 'project.meta-updated'])
        self.apply(plan)
        self.assert_visibility(True, True)
        with a.readonly(self.database) as db:
            r = db.execute("SELECT aggregate_kind,stream_id,application_event_version FROM orchestration_events WHERE event_type='project.meta-updated'").fetchone()
            self.assertEqual(tuple(r), ('project','project',2))
        self.assertEqual(self.plan()['events'], [])

    def test_deleted_project_hides_import_even_if_source_chat_was_kept_projectless(self):
        self.remove_source(project=True, chat=False)
        self.apply(self.plan())
        self.assert_visibility(True, True)

    def test_codex_archived_flag_is_mirrored(self):
        with sqlite3.connect(str(self.index), factory=a.ClosingConnection) as db:
            db.execute('UPDATE threads SET archived=1')
        self.apply(self.plan())
        self.assert_visibility(True, False)

    def test_t3_continued_chat_and_its_project_are_preserved(self):
        self.fixture.mutate("INSERT INTO orchestration_v2_projection_runs(run_id,thread_id,ordinal,provider,status,requested_at,payload_json) VALUES('run','import:codex:latest',1,'codex','completed','0','{}')")
        self.remove_source(project=True)
        plan = self.plan()
        self.assertEqual(plan['events'], [])
        self.assertIn('preserving', plan['threads'][0]['reason'])
        self.assert_visibility(False, False)

    def test_unrelated_native_chat_keeps_project_visible(self):
        self.fixture.mutate("INSERT INTO orchestration_v2_projection_threads(thread_id,project_id,title,default_provider,runtime_mode,interaction_mode,created_at,updated_at,payload_json) VALUES('native','project','Native','codex','full-access','default','0','0','{}')")
        self.remove_source(project=True)
        self.apply(self.plan())
        self.assert_visibility(True, False)

    def test_missing_transcript_is_not_a_deleted_chat(self):
        self.fixture.transcript.unlink()
        self.assertEqual(self.plan()['events'], [])
        self.assert_visibility(False, False)

    def test_changed_codex_home_empty_index_is_not_deletion(self):
        other = self.root / 'other-codex'
        other.mkdir()
        shutil.copy2(self.index, other / 'state_5.sqlite')
        with sqlite3.connect(str(other / 'state_5.sqlite'), factory=a.ClosingConnection) as db:
            db.executescript('DELETE FROM threads; DELETE FROM project_roots; DELETE FROM projects;')
        plan = a.build_plan(self.database, other, archive_state=self.state)
        self.assertEqual(plan['events'], [])
        self.assert_visibility(False, False)

    def test_empty_first_connection_and_invalid_baseline_do_not_archive(self):
        self.remove_source(project=True)
        self.assertEqual(a.build_plan(self.database, self.codex)['events'], [])
        self.assertEqual(a.build_plan(self.database, self.codex, archive_state={'invalid':True})['events'], [])

    def test_archive_can_be_disabled(self):
        self.remove_source(project=True)
        self.assertEqual(self.plan(auto_archive=False)['events'], [])

    def test_source_restore_before_commit_rolls_back_archive(self):
        self.remove_source(project=True)
        plan = self.plan()
        with sqlite3.connect(str(self.index), factory=a.ClosingConnection) as db:
            db.execute("INSERT INTO projects VALUES('restored-project')")
        with self.assertRaises(a.SyncError):
            self.apply(plan)
        self.assert_visibility(False, False)

    def test_running_t3_guard_rolls_back_archive(self):
        self.remove_source(project=True)
        values = iter([False,True])
        with self.assertRaises(a.SyncError):
            a.apply_plan(self.database,self.plan(),self.root/'backups',lambda:next(values))
        self.assert_visibility(False, False)

    def test_missing_project_registry_preserves_project(self):
        self.remove_source()
        with sqlite3.connect(str(self.index), factory=a.ClosingConnection) as db:
            db.executescript('DROP TABLE projects; DROP TABLE project_roots;')
        self.apply(self.plan())
        self.assert_visibility(True, False)

    def test_ambiguous_provider_ownership_is_preserved(self):
        self.fixture.mutate("UPDATE orchestration_v2_projection_provider_threads SET payload_json=json_set(payload_json,'$.nativeThreadRef.nativeId','other')")
        self.remove_source(project=True)
        self.assertEqual(self.plan()['events'], [])

    def test_manually_restored_chat_is_not_automatically_unarchived_from_codex(self):
        self.remove_source()
        self.apply(self.plan())
        with sqlite3.connect(str(self.index), factory=a.ClosingConnection) as db:
            db.execute("INSERT INTO threads VALUES(?,?,?,?,0,'codex-project')",('latest',str(self.fixture.transcript),str(self.fixture.project),'Restored'))
        self.assertEqual(self.plan()['events'], [])
        self.assert_visibility(True, False)

    def test_empty_tracked_project_is_archived_after_registry_removal(self):
        self.remove_source(project=True)
        self.fixture.mutate("UPDATE orchestration_v2_projection_threads SET archived_at='before',payload_json=json_set(payload_json,'$.archivedAt','before')")
        plan = self.plan()
        self.assertEqual([e['type'] for e in plan['events']], ['project.meta-updated'])
        self.apply(plan)
        self.assert_visibility(True, True)

    def add_second_project(self):
        root = self.root / 'other-project'
        transcript = self.codex / 'anchor.jsonl'
        transcript.write_bytes(self.fixture.transcript.read_bytes().replace(b'latest', b'anchor'))
        with sqlite3.connect(str(self.index), factory=a.ClosingConnection) as db:
            db.execute("INSERT INTO projects VALUES('codex-other')")
            db.execute("INSERT INTO project_roots VALUES('codex-other',0,?)", (str(root),))
            db.execute("INSERT INTO threads VALUES(?,?,?,?,0,'codex-other')", ('anchor',str(transcript),str(root),'Anchor'))
        with sqlite3.connect(str(self.database), factory=a.ClosingConnection) as db:
            db.execute("INSERT INTO projection_projects(project_id,title,workspace_root,scripts_json,created_at,updated_at) VALUES('other','Other',?,'[]','0','0')", (str(root),))
        plan = self.plan()
        self.apply(plan)
        self.state = plan['archiveState']
        return root

    def test_upgrade_bootstrap_archives_old_missing_import_with_live_source_anchor(self):
        self.add_second_project()
        self.remove_source(project=True)
        plan = a.build_plan(self.database, self.codex)
        self.apply(plan)
        self.assert_visibility(True, True)

    def test_chat_moved_to_surviving_project_is_moved_instead_of_archived(self):
        root = self.add_second_project()
        with sqlite3.connect(str(self.index), factory=a.ClosingConnection) as db:
            db.execute("UPDATE threads SET project_id='codex-other',cwd=? WHERE id='latest'", (str(root),))
        self.remove_source(project=True, chat=False)
        self.apply(self.plan())
        with a.readonly(self.database) as db:
            t = db.execute("SELECT project_id,archived_at FROM orchestration_v2_projection_threads WHERE thread_id='import:codex:latest'").fetchone()
            self.assertEqual(tuple(t), ('other',None))
            self.assertIsNotNone(db.execute("SELECT archived_at FROM projection_projects WHERE project_id='project'").fetchone()[0])

    def test_archive_state_is_persisted_and_corrupt_state_is_not_trusted(self):
        path = self.root / 'archive-state.json'
        a.save_archive_state(path, self.state)
        self.assertEqual(a.load_archive_state(path), self.state)
        path.write_text('{bad', encoding='utf-8')
        self.assertEqual(a.load_archive_state(path), {'invalid':True})
        for change in ({'identity': None}, {'knownSources':[{}]}, {'projectBindings':{'project':None}}):
            path.write_text(json.dumps(dict(self.state, **change)), encoding='utf-8')
            self.assertEqual(a.load_archive_state(path), {'invalid':True})

    def test_invalid_archive_configuration_is_refused(self):
        with self.assertRaises(a.SyncError):
            self.plan(auto_archive='false')
