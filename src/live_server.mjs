// Loaded inside the pinned T3 server. All live writes use its own EventSink,
// transaction, thread locks and publication path. No external SQLite writer.
import crypto from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
const execute = promisify(execFile);
const queries = [
  'SELECT COALESCE(MAX(sequence),0),COUNT(*) FROM orchestration_events',
  'SELECT * FROM orchestration_v2_projection_metadata ORDER BY projection_name',
  'SELECT thread_id,payload_json FROM orchestration_v2_projection_threads ORDER BY thread_id',
  'SELECT message_id,payload_json FROM orchestration_v2_projection_messages ORDER BY message_id',
  'SELECT project_id,title,workspace_root,deleted_at,archived_at FROM projection_projects ORDER BY project_id',
  'SELECT provider_thread_id,payload_json FROM orchestration_v2_projection_provider_threads ORDER BY provider_thread_id',
  'SELECT thread_id,runtime_payload_json FROM provider_session_runtime ORDER BY thread_id',
  'SELECT run_id,status,payload_json FROM orchestration_v2_projection_runs ORDER BY run_id',
  'SELECT thread_id,turn_item_id,ordinal FROM orchestration_v2_turn_item_positions ORDER BY thread_id,turn_item_id',
];

export function start(ctx) {
  const {fx,sql,eventSink,threadCommands,runtimes,domainEvent,configPath}=ctx;
  return fx.gen(function* () {
    const config=yield* fx.tryPromise(() => fs.readFile(configPath,'utf8').then(s=>JSON.parse(s.replace(/^\uFEFF/,''))));
    if (!config.live_sync || !config.python_exe) return;
    const interval=Math.max(5,Number(config.live_interval_seconds)||300);
    let lastStamp=null;
    let lastCheck=0;
    let stage='startup';
    const saveArchiveState=async stateJson=>{
      const filename=path.join(config.state_dir,'archive-state.json');
      await fs.writeFile(filename+'.live.tmp',stateJson);
      await fs.rename(filename+'.live.tmp',filename);
    };
    const report=async data=>{
      const filename=path.join(config.state_dir,'last-live-sync.json');
      await fs.mkdir(config.state_dir,{recursive:true});
      await fs.writeFile(filename+'.tmp',JSON.stringify({at:new Date().toISOString(),serverPid:process.pid,...data}));
      await fs.rename(filename+'.tmp',filename);
    };
    const worker=async stamp=>{
      let result;
      try {
        result=await execute(config.python_exe,[path.join(path.dirname(configPath),'live_worker.py'),'--config',configPath,...(stamp?['--stamp']:[])],
          {windowsHide:true,timeout:300000,maxBuffer:80*1024*1024,encoding:'utf8'});
      } catch (error) {
        // Do not copy child output (which can contain chat text) into server logs.
        throw new Error('Live sync planner failed; inspect the local configuration and source availability.');
      }
      return JSON.parse(result.stdout);
    };
    const snapshot=()=>fx.gen(function* () {
      const digest=crypto.createHash('sha256');
      for(const query of queries) {
        const rows=yield* sql.unsafe(query);
        for(const row of rows) digest.update(JSON.stringify(Object.values(row))+'\n');
      }
      return digest.digest('hex');
    });
    const tick=fx.gen(function* () {
      stage='source-check';
      const {stamp}=yield* fx.tryPromise(()=>worker(true));
      // Periodically retry even unchanged sources: T3 may have a newly added
      // project, a repaired configuration, or a previously busy native chat.
      if(stamp===lastStamp && Date.now()-lastCheck<300000) return;
      stage='plan-and-backup';
      const plan=yield* fx.tryPromise(()=>worker(false));
      if(!plan.events.length) {
        lastStamp=stamp;
        lastCheck=Date.now();
        yield* fx.tryPromise(()=>saveArchiveState(plan.archiveStateJson));
        yield* fx.tryPromise(()=>report({status:'up_to_date',messages:0,skipped:plan.threads.filter(t=>t.status==='skipped').length}));
        return;
      }
      stage='validate-events';
      const decode=fx.decodeUnknownSync(domainEvent);
      const events=plan.events.filter(e=>e.aggregateKind!=='project').map(event=>decode(event));
      const projectEvents=plan.events.filter(e=>e.aggregateKind==='project');
      stage='commit';
      // One server-owned transaction for events, projections, provider resume
      // state and project archives. Publications happen only after commit.
      let write=eventSink.withProviderBatch(fx.gen(function* () {
        if((yield* snapshot())!==plan.snapshot) return 0;
        // T3 allocates run-less items in the pre-run (0..999999) range unless
        // a position already exists. Reserve the verified transcript order in
        // this same transaction before EventSink normalizes and publishes it.
        for(const event of events.filter(e=>e.type==='turn-item.updated')) {
          const p=event.payload;
          if(!p.id.startsWith('codex-autosync:v1:') || p.runId!==null || p.nodeId!==null
              || !Number.isSafeInteger(p.ordinal) || p.ordinal<0) throw new Error('Invalid import position');
          const occupied=yield* sql.unsafe('SELECT turn_item_id FROM orchestration_v2_turn_item_positions WHERE thread_id=? AND (turn_item_id=? OR ordinal=?)',[p.threadId,p.id,p.ordinal]);
          if(occupied.length) throw new Error('Import position is already occupied');
          yield* sql.unsafe('INSERT INTO orchestration_v2_turn_item_positions(thread_id,turn_item_id,ordinal) VALUES(?,?,?)',[p.threadId,p.id,p.ordinal]);
        }
        const committed=events.length ? yield* eventSink.write({events}) : [];
        for(const event of events) {
          const p=event.payload;
          if(event.type==='provider-thread.updated') {
            const rows=yield* sql.unsafe('SELECT p.workspace_root FROM projection_projects p JOIN orchestration_v2_projection_threads t ON t.project_id=p.project_id WHERE t.thread_id=?',[p.appThreadId]);
            yield* runtimes.upsert({threadId:p.appThreadId,providerName:'codex',providerInstanceId:'codex',
              adapterKey:'codex',runtimeMode:'full-access',status:'stopped',lastSeenAt:plan.events.find(e=>e.id===event.id).payload.updatedAt,
              resumeCursor:{threadId:p.nativeThreadRef.nativeId},runtimePayload:{cwd:rows[0].workspace_root}},
              {onConflict:'ignore'});
          }
        }
        for(const thread of plan.threads.filter(t=>t.action==='move' && t.status==='ready')) {
          yield* sql.unsafe("UPDATE provider_session_runtime SET runtime_payload_json=json_set(COALESCE(runtime_payload_json,'{}'),'$.cwd',(SELECT p.workspace_root FROM projection_projects p JOIN orchestration_v2_projection_threads t ON t.project_id=p.project_id WHERE t.thread_id=?)) WHERE thread_id=?",[thread.threadId,thread.threadId]);
        }
        for(const e of projectEvents) {
          if(e.type!=='project.meta-updated' || !e.payload.archivedAt) throw new Error('Unsupported project event');
          yield* eventSink.commitProjectCommand({commandId:e.id,projectId:e.projectId,
            commandType:'project.meta.update',acceptedAt:fx.dateFromString(e.occurredAt),
            event:{eventId:e.id,aggregateKind:'project',aggregateId:e.projectId,type:e.type,
              occurredAt:e.occurredAt,commandId:e.id,causationEventId:null,correlationId:e.id,metadata:{},payload:e.payload}});
        }
        return committed.length+projectEvents.length;
      }));
      const ids=[...new Set(events.map(e=>e.threadId))].sort();
      for(const id of ids.reverse()) write=threadCommands.withLock(id,write);
      const committed=yield* write;
      if(committed) {
        if(!plan.remainingMessages && !plan.retryBatch) lastStamp=stamp;
        lastCheck=Date.now();
        stage='save-status';
        yield* fx.tryPromise(()=>saveArchiveState(plan.archiveStateJson));
        yield* fx.tryPromise(()=>report({status:'synced',messages:plan.messages,events:committed,backup:plan.backup}));
      } else yield* fx.tryPromise(()=>report({status:'retry_t3_changed',messages:0}));
    });
    const guarded=fx.catchCause(tick,()=>fx.tryPromise(()=>report({status:'error',stage,messages:0,error:'Live update deferred; the next cycle will retry.'})));
    const loop=fx.forever(fx.gen(function* () { yield* guarded; yield* fx.sleep(interval*1000); }));
    yield* fx.forkScoped(loop);
  });
}
