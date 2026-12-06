"""Test the real shutdown handler without touching processes or network."""
import ast, contextlib, hashlib, io, json, socket, sqlite3, sys, tempfile, threading, zipfile
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path.cwd()))
import updater82 as u
tree=ast.parse(Path('freevideo_bridge.py').read_text(encoding='utf-8'))
cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Handler')
fn=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='shutdown_request')
class Request:
    def __init__(self,auth=True):self.auth=auth;self.headers={'Content-Length':'2'};self.rfile=io.BytesIO(b'{}');self.server=NS(shutdown=lambda:None)
    def authorized(self):return self.auth
    def reply(self,status,data):self.result=status,data
class FakeThread:
    def __init__(self,**kw):pass
    def start(self):pass
def absent(*a,**kw):raise ConnectionRefusedError()
@contextlib.contextmanager
def db():
    c=sqlite3.connect(':memory:')
    try:
        c.execute('create table jobs(state text)')
        yield c
    finally:c.close()
ns={'ACTIVITY_LOCK':threading.Lock(),'ACTIVE_POSTS':0,'UPDATE_EXIT':False,'direct81':NS(JOB=None,prepare_running=lambda:False),'cinema':NS(JOB=None),'store':NS(db=db),'socket':NS(create_connection=absent),'threading':NS(Thread=FakeThread),'local_json':lambda *a,**kw:None}
exec(compile(ast.Module(body=[fn],type_ignores=[]),'bridge-shutdown','exec'),ns)
def run(expected,auth=True,active=0,direct=None,render=None):
    ns.update(ACTIVE_POSTS=active,UPDATE_EXIT=False)
    ns['direct81'].JOB=direct;ns['cinema'].JOB=render
    q=Request(auth);ns['shutdown_request'](q)
    assert q.result[0]==expected,q.result
    assert ns['UPDATE_EXIT']==(expected==200)
run(403,False)
run(409,active=1)
run(409,direct={'process':NS(poll=lambda:None)})
run(409,render={'process':NS(poll=lambda:None)})
ns['direct81'].prepare_running=lambda:True
run(409)
ns['direct81'].prepare_running=lambda:False
run(200)
print('Graceful bridge handover safeguards passed')
with tempfile.TemporaryDirectory() as t:
    u.ROOT=Path(t)
    v='12.99.0'
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        for name in ('PromptDock.exe','studio.html','freevideo_bridge.py','updater82.py'):z.writestr(name,'fixture')
        z.writestr('studio-edition.json',json.dumps({'edition':u.EDITION,'version':v}))
    payload=b.getvalue()
    manifest={'edition':u.EDITION,'version':v,'format':1,'archive':f'PromptDock_{v}_Windows.zip','size':len(payload),'sha256':hashlib.sha256(payload).hexdigest()}
    folder,info=u.stage_local(manifest,io.BytesIO(payload),len(payload))
    assert info['version']==v and (folder/'files'/'PromptDock.exe').exists()
    assert not u.progress()['active']
    for bad in ({**manifest,'sha256':'0'*64},{**manifest,'edition':'wrong'},{**manifest,'version':u.VERSION}):
        try:u.stage_local(bad,io.BytesIO(payload),len(payload))
        except ValueError:pass
        else:raise AssertionError('Unsafe package accepted')
    assert len(list((u.ROOT/'.promptdock-updates').glob('stage-*')))==1
print('Offline update verification passed')
