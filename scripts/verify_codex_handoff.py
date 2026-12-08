"""Verify Codex -> native T3 -> restarted Codex with an isolated loopback fixture.

Windows usage: python scripts/verify_codex_handoff.py T3.exe desktop-codex.exe [provider-codex.exe]
No user configuration/credentials/history are copied and no model API is called.
The fixture under .test-data is retained for inspection. This checks the actual
T3 provider and desktop-bundled Codex runtime, not the Codex desktop GUI or LAN.
"""
import http.server, json, os, queue, shutil, socket, subprocess, sys, threading, time, uuid
from pathlib import Path

repo = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo / 'src'))
import autosync as a
import live_runtime

root = repo / '.test-data' / ('handoff-' + uuid.uuid4().hex[:8])
home, codex, project = (root / p for p in ('t3', 'codex', 'project'))
for p in (home, codex, project): p.mkdir(parents=True)
if os.name != 'nt' or len(sys.argv) not in (3, 4):
    raise SystemExit(__doc__)
t3_exe, codex_exe = map(lambda p: str(Path(p).resolve()), sys.argv[1:3])
provider_exe = str(Path(sys.argv[3]).resolve()) if len(sys.argv) == 4 else codex_exe
requests = []

class Mock(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self):
        self.send_response(404); self.end_headers()
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get('Content-Length', '0')))
        requests.append(json.loads(raw))
        n = len(requests)
        answer = 'HANDOFF_ANSWER_' + str(n)
        item = dict(id='msg_' + str(n), type='message', role='assistant', status='completed',
                    content=[dict(type='output_text', text=answer, annotations=[])])
        response = dict(id='resp_' + str(n), object='response', created_at=int(time.time()),
                        status='completed', output=[item], model='gpt-6-astra',
                        usage=dict(input_tokens=10, output_tokens=5, total_tokens=15))
        events = [dict(type='response.created', response={**response, 'status':'in_progress', 'output':[]}),
                  dict(type='response.output_item.added', output_index=0, item={**item, 'content':[], 'status':'in_progress'}),
                  dict(type='response.output_text.delta', item_id=item['id'], output_index=0, content_index=0, delta=answer),
                  dict(type='response.output_item.done', output_index=0, item=item),
                  dict(type='response.completed', response=response)]
        body = ''.join('event: '+e['type']+'\ndata: '+json.dumps(e)+'\n\n' for e in events).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers(); self.wfile.write(body)

mock = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Mock)
threading.Thread(target=mock.serve_forever, daemon=True).start()
(codex / 'config.toml').write_text('''model = "gpt-6-astra"
model_provider = "handoff_fixture"
model_reasoning_effort = "low"
[model_providers.handoff_fixture]
name = "Local handoff fixture"
base_url = "http://127.0.0.1:%s/v1"
wire_api = "responses"
requires_openai_auth = false
supports_websockets = false
''' % mock.server_port, encoding='utf-8')
env = dict(os.environ, CODEX_HOME=str(codex), T3CODE_TELEMETRY_ENABLED='false')
# Do not pass credentials from the user's environment into the fixture.
for key in list(env):
    if key in ('OPENAI_API_KEY', 'CODEX_API_KEY', 'OPENAI_BASE_URL'): env.pop(key)
flags = subprocess.CREATE_NO_WINDOW
clients = []
class Rpc:
    def __init__(self):
        self.log = (root / ('codex-' + str(len(clients)) + '.log')).open('w', encoding='utf-8')
        self.p = subprocess.Popen([codex_exe, 'app-server'], cwd=project, env=env, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=self.log, text=True, encoding='utf-8', creationflags=flags)
        self.q = queue.Queue(); self.i = 0; self.notifications = []
        clients.append(self)
        def read():
            for line in self.p.stdout:
                try: self.q.put(json.loads(line))
                except ValueError: pass
        threading.Thread(target=read, daemon=True).start()
        self.call('initialize', dict(clientInfo=dict(name='handoff_fixture', version='1'), capabilities=dict(experimentalApi=True)))
        self.write(dict(method='initialized', params={}))
    def write(self, value):
        self.p.stdin.write(json.dumps(value)+'\n'); self.p.stdin.flush()
    def call(self, method, params):
        self.i += 1; n = self.i
        self.write(dict(id=n, method=method, params=params))
        deadline = time.monotonic()+60
        while time.monotonic()<deadline:
            x = self.q.get(timeout=max(.1, deadline-time.monotonic()))
            if x.get('id') == n:
                if 'error' in x: raise RuntimeError(method + ': '+json.dumps(x['error']))
                return x['result']
            self.notifications.append(x)
        raise TimeoutError(method)
    def turn(self, tid, message):
        self.call('turn/start', dict(threadId=tid, input=[dict(type='text', text=message)]))
        deadline=time.monotonic()+60
        while time.monotonic()<deadline:
            x=self.q.get(timeout=max(.1,deadline-time.monotonic()))
            if x.get('method')=='turn/completed':
                assert x['params']['turn']['status']=='completed',x
                return
            self.notifications.append(x)
        raise TimeoutError('turn')
    def close(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            try: self.p.wait(timeout=15)
            except subprocess.TimeoutExpired: self.p.terminate(); self.p.wait(timeout=10)
        self.log.close()

server = None
subscriber = None
log = (root/'t3.log').open('w',encoding='utf-8')
def stop():
    global server
    if server and server.poll() is None:
        server.terminate(); server.wait(timeout=20)
    server=None
try:
    c=Rpc()
    first=c.call('thread/start',dict(cwd=str(project), approvalPolicy='never', sandbox='read-only'))
    tid=first['thread']['id']
    c.turn(tid, 'HANDOFF_QUESTION_1')
    c.close()
    print('Original Codex turn saved',flush=True)

    live_runtime.prepare(Path(t3_exe),root/'runtime')
    entry=root/'runtime/server.asar/apps/server/dist/bin.mjs'
    with socket.socket() as s: s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
    tenv=dict(env,ELECTRON_RUN_AS_NODE='1',T3CODE_HOME=str(home),T3CODE_PORT=str(port),T3CODE_HOST='127.0.0.1',T3CODE_NO_BROWSER='1')
    (home/'userdata').mkdir(exist_ok=True)
    (home/'userdata/settings.json').write_text(json.dumps(dict(providerInstances=dict(codex=dict(driver='codex',usageAccess='allowed',config=dict(binaryPath=provider_exe,homePath=str(codex)))))),encoding='utf-8')
    def cli(*args):
        p=subprocess.run([t3_exe,str(entry),*args,'--base-dir',str(home)],env=tenv,cwd=project,
                         capture_output=True,text=True,encoding='utf-8',timeout=90,creationflags=flags)
        if p.returncode: raise RuntimeError(p.stdout[-3500:]+p.stderr[-3500:])
        return p.stdout
    def start():
        global server
        server=subprocess.Popen([t3_exe,str(entry),'serve','--base-dir',str(home)],env=tenv,cwd=project,
                                stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=flags)
        deadline=time.monotonic()+60
        while time.monotonic()<deadline:
            if server.poll() is not None: raise RuntimeError('T3 exited')
            try:
                if json.loads((home/'userdata/server-runtime.json').read_text())['pid']==server.pid:return
            except (OSError,ValueError):pass
            time.sleep(.2)
        raise TimeoutError('T3 start')
    start(); cli('project','add',str(project),'--title','Handoff fixture'); stop()
    database=home/'userdata/statev2.sqlite'
    plan=a.build_plan(database,codex)
    a.apply_plan(database,plan,root/'backups',lambda:False,shutil.which('node'))
    start()
    shown=cli('thread','show','import:codex:'+tid,'--json')
    assert 'HANDOFF_ANSWER_1' in shown,shown
    sent=cli('thread','send','import:codex:'+tid,'HANDOFF_QUESTION_2','--wait','--json')
    assert 'HANDOFF_ANSWER_2' in sent,sent
    print('T3 native continuation completed',flush=True)
    with a.readonly(database) as db:
        refs=[json.loads(r[0])['nativeThreadRef']['nativeId'] for r in db.execute('SELECT payload_json FROM orchestration_v2_projection_provider_threads')]
        assert refs==[tid],refs
    stop()
    # Same desktop-bundled Codex executable, fresh process, same persisted thread.
    reader=Rpc()
    resumed=reader.call('thread/resume',dict(threadId=tid,excludeTurns=True))
    assert resumed['thread']['id']==tid
    items=reader.call('thread/items/list',dict(threadId=tid,limit=100))
    encoded=json.dumps(items)
    assert 'HANDOFF_QUESTION_2' in encoded and 'HANDOFF_ANSWER_2' in encoded,encoded[:1000]
    reader.turn(tid,'HANDOFF_QUESTION_3')
    assert 'HANDOFF_ANSWER_2' in json.dumps(requests[-1]),'Next turn lost T3 context'
    reader.close()
    # Repeat the complete round trip, including the formerly blocked T3 refresh.
    for question in (4, 6):
        plan=a.build_plan(database,codex)
        assert plan['messages']==2,plan['threads']
        a.apply_plan(database,plan,root/'backups',lambda:False,shutil.which('node'))
        assert a.build_plan(database,codex)['events']==[], 'Duplicate import after handoff'
        start()
        shown=json.loads(cli('thread','show','import:codex:'+tid,'--messages','100','--json'))
        texts=[m['text'] for m in shown['messages']]
        assert len(texts)==(question-1)*2 and len(texts)==len(set(texts)),texts
        assert 'HANDOFF_ANSWER_'+str(question-1) in texts
        cli('thread','send','import:codex:'+tid,'HANDOFF_QUESTION_'+str(question),'--wait','--json')
        assert 'HANDOFF_ANSWER_'+str(question-1) in json.dumps(requests[-1]),'T3 lost Codex context'
        stop()
        reader=Rpc()
        reader.call('thread/resume',dict(threadId=tid,excludeTurns=True))
        items=reader.call('thread/items/list',dict(threadId=tid,limit=100))
        assert 'HANDOFF_ANSWER_'+str(question) in json.dumps(items)
        reader.turn(tid,'HANDOFF_QUESTION_'+str(question+1))
        assert 'HANDOFF_ANSWER_'+str(question) in json.dumps(requests[-1]),'Codex lost T3 context'
        reader.close()
    plan=a.build_plan(database,codex)
    assert plan['messages']==2,plan['threads']
    a.apply_plan(database,plan,root/'backups',lambda:False,shutil.which('node'))
    assert not a.build_plan(database,codex)['events']
    with a.readonly(database) as db:
        assert db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_messages').fetchone()[0]==14
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    # The same reconciliation must also publish to connected clients without a server restart.
    program=root/'program'; program.mkdir()
    for name in ('autosync.py','transcripts.py','writer.cjs','live_worker.py','live_server.mjs'):
        shutil.copyfile(repo/'src'/name,program/name)
    config=program/'config.json'
    config.write_text(json.dumps(dict(t3_home=str(home),codex_home=str(codex),state_dir=str(root/'state'),
                                     live_sync=True,live_interval_seconds=5,python_exe=sys.executable)),encoding='utf-8')
    tenv.update(T3CODE_SYNC_LIVE_MODULE=(program/'live_server.mjs').as_uri(),T3CODE_SYNC_LIVE_CONFIG=str(config))
    start()
    token=cli('auth','session','issue','--token-only').strip()
    client_result=root/'clients-result.json'
    client_config=root/'clients.json'
    client_config.write_text(json.dumps(dict(origin='http://127.0.0.1:'+str(port),token=token,
        result=str(client_result),threadId='import:codex:'+tid,expectedText='HANDOFF_ANSWER_8')),encoding='utf-8')
    subscriber=subprocess.Popen([shutil.which('node'),str(repo/'scripts/probe_live_clients.cjs'),str(client_config)],
                                stdout=log,stderr=log,creationflags=flags)
    deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        try:
            if all(s['ready'] for s in json.loads(client_result.read_text())): break
        except (OSError,ValueError): pass
        time.sleep(.2)
    else: raise AssertionError('Client subscription timeout')
    reader=Rpc()
    reader.call('thread/resume',dict(threadId=tid,excludeTurns=True))
    reader.turn(tid,'HANDOFF_QUESTION_8'); reader.close()
    assert subscriber.wait(timeout=60)==0,'Live publication failed'
    assert all(s['updated'] for s in json.loads(client_result.read_text()))
    assert 'HANDOFF_ANSWER_8' in cli('thread','show','import:codex:'+tid,'--json')
    with a.readonly(database) as db:
        assert db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_messages').fetchone()[0]==16
    assert a.build_plan(database,codex)['events']==[]
    # Chats originally created in T3 must keep their native ID as well, without a duplicate import.
    cli('thread','start',str(project),'NATIVE_CREATED_QUESTION','--provider','codex','--model','gpt-6-astra','--wait','--json')
    with a.readonly(database) as db:
        roots=[(r[0],json.loads(r[1])['nativeThreadRef']['nativeId']) for r in db.execute(
            "SELECT thread_id,payload_json FROM orchestration_v2_projection_provider_threads WHERE thread_id NOT LIKE 'import:%' AND owner_node_id IS NULL")]
    assert len(roots)==1,roots
    new_t3,new_codex=roots[0]
    stop()
    reader=Rpc()
    reader.call('thread/resume',dict(threadId=new_codex,excludeTurns=True))
    assert 'NATIVE_CREATED_QUESTION' in json.dumps(reader.call('thread/items/list',dict(threadId=new_codex,limit=100)))
    reader.turn(new_codex,'NATIVE_CREATED_FOLLOWUP')
    assert 'HANDOFF_ANSWER_9' in json.dumps(requests[-1])
    reader.close()
    plan=a.build_plan(database,codex)
    assert plan['messages']==2,plan['threads']
    a.apply_plan(database,plan,root/'backups',lambda:False,shutil.which('node'))
    assert a.build_plan(database,codex)['events']==[]
    start()
    assert 'HANDOFF_ANSWER_10' in cli('thread','show',new_t3,'--json')
    with a.readonly(database) as db:
        assert db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_threads').fetchone()[0]==2
        assert db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_messages').fetchone()[0]==20
    result=dict(passed=True,threadId=tid,turns=10,roundTrips=3,liveClients=2,t3CreatedChat=True,modelApiCalls=0,loopbackResponses=len(requests),
                t3Version='0.1.14',codexBinary=codex_exe,providerBinary=provider_exe,fixture=str(root))
    (root/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result),flush=True)
finally:
    stop()
    if subscriber and subscriber.poll() is None:
        subscriber.terminate(); subscriber.wait(timeout=10)
    for c in clients:c.close()
    log.close(); mock.shutdown()
