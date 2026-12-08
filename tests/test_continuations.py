"""Native identity, divergence, ordering and idempotence for repeated handoffs."""
import json
import sqlite3
import subprocess
import unittest
from unittest.mock import patch

import test_latest_schema as fixtures
from test_autosync import record, terminal
import autosync as a


class ContinuationTests(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.LatestSchemaTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.f.apply()
        self.tid = 'import:codex:latest'
        with a.readonly(self.f.database) as db:
            self.thread = json.loads(db.execute('SELECT payload_json FROM orchestration_v2_projection_threads').fetchone()[0])
            self.provider = json.loads(db.execute('SELECT payload_json FROM orchestration_v2_projection_provider_threads').fetchone()[0])
        self.source_turn('native-turn', 'native question', 'native answer', '20', 'native-answer')
        native_events = []
        for role, text, second in [('user', 'native question', '00'), ('assistant', 'native answer', '01')]:
            # T3 receives the same message at a different time. Identity, not fuzzy time, aligns it.
            pair = a.event_pair(self.tid, dict(role=role, text=text, createdAt='2026-11-20T08:20:'+second+'.137Z'),
                                1000001 if role == 'user' else 1000002)
            for event in pair:
                event['payload'].update(runId='run', nodeId='root')
            item = pair[1]['payload']
            item['providerThreadId'] = self.provider['id']
            if role == 'assistant':
                item.update(providerTurnId='provider-turn', nativeItemRef=dict(driver='codex', nativeId='native-answer', strength='strong'))
            native_events.extend(pair)
        with a.readonly(self.f.database) as db:
            token = a.snapshot_token(db)
        imported = json.loads(json.dumps(native_events))
        for event in imported:
            event['payload'].update(runId=None,nodeId=None)
        a.apply_plan(self.f.database, dict(snapshot=token, events=imported, sources={}), self.f.root/'backups', lambda:False)
        # Fixture-only native events; the production writer correctly refuses to manufacture native runs.
        subprocess.run(['node','-e', """
const d=new(require('node:sqlite').DatabaseSync)(process.argv[1]);
for(const e of JSON.parse(require('node:fs').readFileSync(0,'utf8'))){
 const p=e.payload;
 if(e.type==='message.updated')d.prepare('UPDATE orchestration_v2_projection_messages SET run_id=?,node_id=?,payload_json=? WHERE message_id=?').run(p.runId,p.nodeId,JSON.stringify(p),p.id);
 else d.prepare('UPDATE orchestration_v2_projection_turn_items SET run_id=?,node_id=?,provider_thread_id=?,provider_turn_id=?,payload_json=? WHERE turn_item_id=?').run(p.runId,p.nodeId,p.providerThreadId,p.providerTurnId,JSON.stringify(p),p.id);
 d.prepare('UPDATE orchestration_events SET payload_json=? WHERE event_id=?').run(JSON.stringify(p),e.id);
}d.close();
""",str(self.f.database)],input=json.dumps(native_events),text=True,check=True,capture_output=True)
        self.run = dict(id='run', threadId=self.tid, providerInstanceId='codex', providerThreadId=self.provider['id'],
                        status='completed', ordinal=1)
        self.attempt = dict(id='attempt', runId='run', nativeThreadId='latest', providerThreadId=self.provider['id'])
        self.turn = dict(id='provider-turn', runAttemptId='attempt', providerThreadId=self.provider['id'], status='completed',
                         nativeTurnRef=dict(driver='codex', nativeId='native-turn', strength='strong'))
        with self.write() as db:
            db.execute("INSERT INTO orchestration_v2_projection_runs(run_id,thread_id,ordinal,provider,provider_thread_id,status,requested_at,payload_json,provider_instance_id) VALUES('run',?,1,'codex',?,'completed','0',?,'codex')",
                       (self.tid,self.provider['id'],json.dumps(self.run)))
            self.event(db, 'run-attempt.updated', self.attempt)
            self.event(db, 'provider-turn.updated', self.turn)
            self.catch_up(db)
        self.source_turn('external-turn', 'external question', 'external answer', '30', 'external-answer')

    def write(self):
        return sqlite3.connect(str(self.f.database), factory=a.ClosingConnection)

    def event(self, db, kind, value):
        seq = db.execute('SELECT COALESCE(MAX(sequence),0)+1 FROM orchestration_events').fetchone()[0]
        db.execute("INSERT INTO orchestration_events(event_id,aggregate_kind,stream_id,stream_version,event_type,occurred_at,actor_kind,payload_json,metadata_json,application_event_version) VALUES(?, 'thread', ?, ?, ?, '2026-11-20T08:20:02.000Z','server',?,'{}',2)",
                   ('fixture:'+str(seq),self.tid,seq,kind,json.dumps(value)))

    def catch_up(self, db):
        db.execute('UPDATE orchestration_v2_projection_metadata SET last_sequence=(SELECT MAX(sequence) FROM orchestration_events)')

    def source_turn(self, turn_id, question, answer, minute, item_id):
        started = dict(type='event_msg', timestamp='2026-11-20T08:'+minute+':00.000Z', payload=dict(type='task_started', turn_id=turn_id))
        rows = [started, record('user', question, '2026-11-20T08:'+minute+':00.000Z',
                               internal_chat_message_metadata_passthrough={'turn_id':turn_id}),
                record('assistant', answer, '2026-11-20T08:'+minute+':01.000Z', id=item_id,
                       internal_chat_message_metadata_passthrough={'turn_id':turn_id}), terminal()]
        with self.f.transcript.open('a',encoding='utf-8') as stream:
            stream.write(''.join(json.dumps(r)+'\n' for r in rows))

    def plan(self):
        return a.build_plan(self.f.database,self.f.codex)

    def assert_deferred(self):
        plan = self.plan()
        self.assertEqual(plan['events'],[])
        self.assertEqual(plan['threads'][0]['status'],'skipped')

    def test_append_preserves_native_events_and_is_idempotent(self):
        original = self.f.transcript.read_bytes()
        with a.readonly(self.f.database) as db:
            before = db.execute("SELECT payload_json FROM orchestration_v2_projection_messages WHERE run_id='run' ORDER BY message_id").fetchall()
        plan = self.plan()
        self.assertEqual(plan['messages'],2)
        self.assertEqual([e['payload']['text'] for e in plan['events'] if e['type']=='message.updated'],['external question','external answer'])
        self.f.apply(plan)
        self.assertEqual(self.plan()['events'],[])
        self.assertEqual(original,self.f.transcript.read_bytes())
        with a.readonly(self.f.database) as db:
            self.assertEqual([r[0] for r in before], [r[0] for r in db.execute("SELECT payload_json FROM orchestration_v2_projection_messages WHERE run_id='run' ORDER BY message_id")])
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            self.assertEqual(db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_messages').fetchone()[0],6)

    def test_busy_or_failed_run_is_not_imported(self):
        for status in ('running','interrupted','failed','rolled_back'):
            with self.subTest(status=status), self.write() as db:
                self.run['status']=status
                db.execute('UPDATE orchestration_v2_projection_runs SET status=?,payload_json=?',(status,json.dumps(self.run)))
            self.assert_deferred()

    def test_different_provider_session_is_not_imported(self):
        self.provider['nativeThreadRef']['nativeId']='some-other-session'
        with self.write() as db:
            db.execute('UPDATE orchestration_v2_projection_provider_threads SET payload_json=?',(json.dumps(self.provider),))
        self.assert_deferred()

    def test_rewritten_native_text_is_not_imported(self):
        self.f.transcript.write_text(self.f.transcript.read_text(encoding='utf-8').replace('native answer','changed answer'),encoding='utf-8')
        self.assert_deferred()

    def test_wrong_item_id_is_not_matched_by_text(self):
        self.f.transcript.write_text(self.f.transcript.read_text(encoding='utf-8').replace('native-answer','wrong-item'),encoding='utf-8')
        self.assert_deferred()

    def test_missing_or_changed_turn_id_is_not_matched_by_text(self):
        self.f.transcript.write_text(self.f.transcript.read_text(encoding='utf-8').replace('native-turn','wrong-turn'),encoding='utf-8')
        self.assert_deferred()

    def test_canonical_user_message_inherits_its_own_started_turn(self):
        rows=[json.loads(line) for line in self.f.transcript.read_text(encoding='utf-8').splitlines()]
        for row in rows:
            payload=row.get('payload',{})
            if payload.get('role')=='user' and payload.get('internal_chat_message_metadata_passthrough',{}).get('turn_id')=='native-turn':
                row.update(type='event_msg',payload=dict(type='user_message',message='native question'))
        self.f.transcript.write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf-8')
        self.assertEqual(self.plan()['messages'],2)

    def test_legacy_external_turn_does_not_inherit_a_completed_native_turn(self):
        with self.f.transcript.open('a',encoding='utf-8') as stream:
            stream.write(json.dumps(record('user','legacy followup','2026-11-20T08:40:00.000Z'))+'\n'+json.dumps(terminal())+'\n')
        self.assertEqual(self.plan()['messages'],3)

    def test_same_reply_in_a_later_turn_is_imported_once(self):
        self.source_turn('another-external-turn','native question','native answer','40','different-answer')
        self.assertEqual(self.plan()['messages'],4)
        self.f.apply(self.plan())
        self.assertEqual(self.plan()['events'],[])

    def test_unfinished_external_tail_is_deferred(self):
        with self.f.transcript.open('a',encoding='utf-8') as stream:
            stream.write(json.dumps(record('user','still working','2026-11-20T08:40:00.000Z'))+'\n')
        self.assertEqual(self.plan()['messages'],2)

    def test_pending_projection_changes_are_deferred(self):
        with self.write() as db:
            self.event(db,'provider-turn.updated',self.turn)
        self.assert_deferred()

    def test_fork_and_workspace_changes_are_deferred(self):
        def save_thread():
            subprocess.run(['node','-e',"const d=new(require('node:sqlite').DatabaseSync)(process.argv[1]);d.prepare('UPDATE orchestration_v2_projection_threads SET payload_json=?').run(require('node:fs').readFileSync(0,'utf8'));d.close();",str(self.f.database)],
                           input=json.dumps(self.thread),text=True,check=True,capture_output=True)
        self.thread['forkedFrom']={'threadId':'another'}
        save_thread()
        self.assert_deferred()
        self.thread['forkedFrom']=None
        save_thread()
        with sqlite3.connect(str(self.f.codex/'state_5.sqlite'),factory=a.ClosingConnection) as db:
            db.execute("UPDATE threads SET cwd='different-project'")
        self.assert_deferred()

    def test_fair_partial_batches_keep_native_alignment(self):
        with patch.object(a,'MAX_BATCH_MESSAGES',1):
            self.f.apply(self.plan())
            self.assertEqual(self.plan()['messages'],1)
            self.f.apply(self.plan())
            self.assertEqual(self.plan()['events'],[])

    def test_missing_external_turn_before_native_turn_is_inserted_in_order(self):
        data=self.f.transcript.read_text(encoding='utf-8')
        before=data.splitlines()
        # Insert a completed Codex turn between the initial baseline and T3's native turn.
        missing=[record('user','missed question','2026-11-20T08:10:00.000Z'),
                 record('assistant','missed answer','2026-11-20T08:10:01.000Z'),terminal()]
        offset=next(i for i,line in enumerate(before) if 'task_started' in line)
        self.f.transcript.write_text('\n'.join(before[:offset]+[json.dumps(r) for r in missing]+before[offset:])+'\n',encoding='utf-8')
        plan=self.plan()
        self.assertEqual(plan['messages'],4)
        entries=[e['payload'] for e in plan['events'] if e['type']=='turn-item.updated']
        self.assertLess(entries[1]['ordinal'],1000001)
        self.assertGreater(entries[2]['ordinal'],1000002)
        self.f.apply(plan)
        self.assertEqual(self.plan()['events'],[])


if __name__=='__main__':
    unittest.main()
