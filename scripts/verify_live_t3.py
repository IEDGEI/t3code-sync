"""Verify pinned Windows T3 live import, two clients and background-host lifecycle.

Usage: python scripts/verify_live_t3.py "C:/path/T3 Code (Beta).exe"
Creates only disposable synthetic data under .test-data; never calls a model.
"""
import json,os,shutil,socket,sqlite3,subprocess,sys,time,uuid
from pathlib import Path
repo=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(repo/'src'))
import autosync as a
import live_runtime
import live_host
sys.path.insert(0,str(repo/'scripts'))
import build_package
import zipfile
os.environ["T3CODE_TELEMETRY_ENABLED"]="false"
root=repo/'.test-data'/('live-'+uuid.uuid4().hex[:8])
home,codex,project,program=(root/p for p in ('t3','codex','project','program'))
for p in (home,codex,project,program): p.mkdir(parents=True)
for name in ('live_server.mjs','live_worker.py','autosync.py','transcripts.py','writer.cjs','live_host.py','live_runtime.py'):
    shutil.copyfile(repo/'src'/name,program/name)
binary=Path(sys.argv[1]).resolve()
live_runtime.prepare(binary, root/'runtime')
entry=root/'runtime/server.asar/apps/server/dist/bin.mjs'
with socket.socket() as sock:
    sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
config=dict(t3_home=str(home),codex_home=str(codex),state_dir=str(home/'codex-autosync'),
    t3_exe=str(binary),node_exe=shutil.which('node'),python_exe=sys.executable,
    live_sync=True,live_interval_seconds=5,live_port=port,live_runtime_dir=str(root/'runtime'))
configpath=program/'config.json'
configpath.write_text(json.dumps(config),encoding='utf-8')
env=dict(os.environ,ELECTRON_RUN_AS_NODE='1',T3CODE_HOME=str(home),T3CODE_PORT=str(port),
    T3CODE_TELEMETRY_ENABLED='false',T3CODE_SYNC_LIVE_MODULE=(program/'live_server.mjs').as_uri(),
    T3CODE_SYNC_LIVE_CONFIG=str(configpath))
transcript=codex/'chat.jsonl'
def turn(question,answer,day):
    with transcript.open('a',encoding='utf-8') as f:
        for role,text in [('user',question),('assistant',answer)]:
            f.write(json.dumps(dict(type='response_item',timestamp='2026-12-%02dT00:00:00Z'%day,
                payload=dict(type='message',role=role,content=[dict(type='input_text',text=text)])))+'\n')
        f.write(json.dumps(dict(type='event_msg',timestamp='2026-12-%02dT00:01:00.000Z'%day,payload=dict(type='task_complete')))+'\n')
transcript.write_text(json.dumps(dict(type='session_meta',payload=dict(id='live-acceptance',cwd=str(project))))+'\n')
turn('Initial question','Initial answer',1)
with sqlite3.connect(str(codex/'state_5.sqlite'),factory=a.ClosingConnection) as db:
    db.execute('CREATE TABLE threads(id TEXT,rollout_path TEXT,cwd TEXT,name TEXT,archived INTEGER)')
    db.executescript("CREATE TABLE projects(id TEXT PRIMARY KEY); CREATE TABLE project_roots(project_id TEXT,position INTEGER,path TEXT); ALTER TABLE threads ADD COLUMN project_id TEXT;")
    db.execute("INSERT INTO projects VALUES('source-project')")
    db.execute("INSERT INTO project_roots VALUES('source-project',0,?)",(str(project),))
    db.execute('INSERT INTO threads VALUES(?,?,?,?,0,?)',('live-acceptance',str(transcript),str(project),'Live acceptance','source-project'))
server=None
managed=False
subscriber=None
log=(root/'server.log').open('w',encoding='utf-8')
def cli(*args):
    p=subprocess.run([str(binary),str(entry),*args,'--base-dir',str(home)],env=env,cwd=project,
        capture_output=True,text=True,encoding='utf-8',timeout=60,creationflags=subprocess.CREATE_NO_WINDOW)
    if p.returncode: raise RuntimeError(p.stderr[-2500:]+p.stdout[-1000:])
    return p.stdout
def start():
    global server
    server=subprocess.Popen([str(binary),str(entry),'serve','--base-dir',str(home)],env=env,cwd=project,
        stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    deadline=time.monotonic()+60
    while time.monotonic()<deadline:
        if server.poll() is not None: raise RuntimeError((root/'server.log').read_text(encoding='utf-8')[-7000:])
        try:
            r=json.loads((home/'userdata/server-runtime.json').read_text())
            if r['pid']==server.pid: return
        except (OSError,ValueError): pass
        time.sleep(.2)
    raise RuntimeError('Server startup timeout')
def stop():
    global server, managed
    if managed and live_host.own_host(config):
        live_host.stop(config)
    managed=False
    if server is not None and server.poll() is None:
        subprocess.run(['taskkill','/PID',str(server.pid),'/T','/F'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        server.wait(timeout=20)
    server=None
try:
    start()
    cli('project','add',str(project),'--title','Live acceptance')
    stop()
    database=home/'userdata/statev2.sqlite'
    p=a.build_plan(database,codex)
    a.apply_plan(database,p,home/'seed-backups',lambda:False,config['node_exe'])
    live_host.write_json(home/'userdata/desktop-settings.json',dict(localEnvironmentEnabled=False))
    live_host.start(config,configpath)
    managed=True
    pid=live_host.own_host(config)['serverPid']
    live_host.start(config,configpath)  # Opening twice must reuse the same host.
    assert live_host.own_host(config)['serverPid']==pid
    assert 'Initial answer' in cli('thread','show','import:codex:live-acceptance','--json')
    token=cli('auth','session','issue','--token-only').strip()
    client_config=root/'client-config.json'
    client_result=root/'client-result.json'
    client_config.write_text(json.dumps(dict(origin='http://127.0.0.1:'+str(port),token=token,result=str(client_result))),encoding='utf-8')
    subscriber=subprocess.Popen([config['node_exe'],str(repo/'scripts/probe_live_clients.cjs'),str(client_config)],
        stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        try:
            states=json.loads(client_result.read_text(encoding='utf-8'))
            if len(states)==2 and all(s['ready'] for s in states): break
        except (OSError,ValueError): pass
        time.sleep(.2)
    else:
        raise AssertionError('Client subscriptions did not start: '+(Path(str(client_result)+'.error').read_text(encoding='utf-8') if Path(str(client_result)+'.error').exists() else 'no response'))
    turn('Live followup question','Live followup answer',2)
    deadline=time.monotonic()+60
    latest={}
    while time.monotonic()<deadline:
        try: latest=json.loads((home/'codex-autosync/last-live-sync.json').read_text(encoding='utf-8'))
        except (OSError,ValueError): pass
        if latest.get('status')=='synced': break
        time.sleep(.5)
    assert latest.get('status')=='synced',latest
    assert live_host.own_host(config)['serverPid']==pid
    shown=cli('thread','show','import:codex:live-acceptance','--json')
    assert 'Live followup answer' in shown,shown
    assert subscriber.wait(timeout=15)==0
    assert all(s['updated'] for s in json.loads(client_result.read_text(encoding='utf-8')))
    with a.readonly(database) as db:
        assert db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_messages').fetchone()[0]==4
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    time.sleep(6)
    with a.readonly(database) as db:
        assert db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_messages').fetchone()[0]==4
    def wait_db(check):
        deadline=time.monotonic()+45
        while time.monotonic()<deadline:
            with a.readonly(database) as db:
                if check(db): return
            time.sleep(.5)
        raise AssertionError('Live verification timed out: '+(home/'codex-autosync/last-live-sync.json').read_text(encoding='utf-8'))
    # A later batch must still recognize timestamps normalized by EventSink.
    turn('Another question','Another completed answer',3)
    wait_db(lambda db: db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_messages').fetchone()[0]==6)
    # Import a missing chat, then archive removals without deleting text.
    other=codex/'other.jsonl'
    original_text=transcript.read_text(encoding='utf-8')
    other.write_text(original_text.replace('live-acceptance','live-other'),encoding='utf-8')
    with sqlite3.connect(str(codex/'state_5.sqlite'),factory=a.ClosingConnection) as db:
        db.execute('INSERT INTO threads VALUES(?,?,?,?,0,?)',('live-other',str(other),str(project),'Live other','source-project'))
    wait_db(lambda db: db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_messages').fetchone()[0]==12)
    assert 'Live followup answer' in cli('thread','show','import:codex:live-other','--json')
    with sqlite3.connect(str(codex/'state_5.sqlite'),factory=a.ClosingConnection) as db:
        db.executescript('DELETE FROM threads; DELETE FROM project_roots; DELETE FROM projects;')
    wait_db(lambda db: db.execute('SELECT COUNT(*) FROM projection_projects WHERE archived_at IS NOT NULL').fetchone()[0]==1)
    with a.readonly(database) as db:
        assert db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_threads WHERE archived_at IS NOT NULL').fetchone()[0]==2
        assert db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_messages').fetchone()[0]==12
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    assert live_host.own_host(config)['serverPid']==pid
    assert transcript.read_text(encoding='utf-8')==original_text
    stop()
    # Exercise the distributed Install.cmd, including a live upgrade from a
    # running 60-second host. No UI or actual user shortcut is opened/changed.
    install_binary=binary
    if live_host.desktop_pids(config):
        app=root/'isolated-app'; app.mkdir()
        for source in binary.parent.iterdir():
            if source.is_file(): shutil.copyfile(source,app/('T3 Code Installer Test.exe' if source==binary else source.name))
        (app/'resources').mkdir()
        shutil.copyfile(binary.parent/'resources/server.asar',app/'resources/server.asar')
        shutil.copytree(binary.parent/'resources/server.asar.unpacked',app/'resources/server.asar.unpacked')
        install_binary=app/'T3 Code Installer Test.exe'
    with zipfile.ZipFile(build_package.build()) as package:
        package.extractall(root/'package')
    package_root=root/'package'/build_package.FOLDER
    install=root/'installed'; shortcuts=root/'shortcuts'; shortcuts.mkdir()
    def install_package():
        args=[str(package_root/'Install.cmd'),'-NoLaunch','-SkipExistingShortcuts',
              '-T3Home',str(home),'-CodexHome',str(codex),'-T3Exe',str(install_binary),
              '-PythonExe',sys.executable,'-NodeExe',shutil.which('node'),
              '-InstallDir',str(install),'-ShortcutDir',str(shortcuts)]
        command=subprocess.list2cmdline([os.environ.get('COMSPEC','cmd.exe'),'/d','/s','/c'])+' "'+subprocess.list2cmdline(args)+'"'
        result=subprocess.run(command,input=b'\r\n',capture_output=True,timeout=120,creationflags=subprocess.CREATE_NO_WINDOW)
        assert result.returncode==0,(result.stdout+result.stderr).decode(errors='replace')[-5000:]
    install_package()
    installed_path=install/'live-mode/config.json'
    config=live_host.read_json(installed_path);managed=True
    assert config['live_interval_seconds']==300 and config['live_host_lifetime']=='desktop'
    first_host=live_host.own_host(config);assert first_host
    assert live_host.read_json(install/'config.json')['live_host_config']==str(installed_path.resolve())
    assert (shortcuts/'T3 Code (Live Sync).lnk').is_file()
    stop()
    config['live_interval_seconds']=60
    live_host.write_json(installed_path,config)
    subprocess.run([sys.executable,str(install/'live-mode/live_host.py'),'--config',str(installed_path),'--start'],
                   check=True,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    managed=True
    old_host=live_host.own_host(config);assert old_host
    install_package()
    config=live_host.read_json(installed_path)
    assert config['live_interval_seconds']==300
    assert config['live_port']==first_host['port']
    assert live_host.own_host(config)['serverPid']!=old_host['serverPid']
    for name in ('autosync.py','transcripts.py','writer.cjs'):
        assert (install/name).read_bytes()==(repo/'src'/name).read_bytes()
    for name in ('autosync.py','transcripts.py','writer.cjs','live_worker.py','live_server.mjs','live_runtime.py','live_host.py'):
        assert (install/'live-mode'/name).read_bytes()==(repo/'src'/name).read_bytes()
    with a.readonly(database) as db:
        assert db.execute('SELECT COUNT(*) FROM orchestration_v2_projection_messages').fetchone()[0]==12
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    print(json.dumps(dict(success=True,serverRestarted=False,clients=2,backgroundHost=True,importedMessages=12,archivedChats=2,archivedProjects=1,
        defaultInstallerLive=True,upgradeIntervalSeconds=300,pairingPortPreserved=True,report=latest,root=str(root))))
finally:
    if subscriber is not None and subscriber.poll() is None: subscriber.terminate();subscriber.wait(timeout=10)
    stop();log.close()
    print('Test data: '+str(root).encode(sys.stdout.encoding or 'utf-8',errors='backslashreplace').decode(sys.stdout.encoding or 'utf-8'))
