"""Exercise actual bridge forwarding code without starting GPU processes."""
import ast, errno, urllib.request, urllib.error
from pathlib import Path
from urllib.parse import urlsplit
tree=ast.parse(Path('freevideo_bridge.py').read_text(encoding='utf-8'))
cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Handler')
fn=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='forward')
class Down:
    def __init__(self,reason):self.reason=reason
    def open(self,*args,**kwargs):raise urllib.error.URLError(self.reason)
class Request:
    path='/system_stats'
    def authorized(self):return True
    def target(self):return 'http://127.0.0.1:8188'
    def reply(self,status,data):self.result=status,data
for reason,expected in [(ConnectionRefusedError(errno.ECONNREFUSED,'refused'),503),(OSError(10061,'refused'),503),(TimeoutError('timeout'),502)]:
    ns={'urlsplit':urlsplit,'urllib':urllib,'GET_PATHS':{'/system_stats'},'OPENER':Down(reason)}
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'bridge-forward','exec'),ns)
    req=Request()
    ns['forward'](req,'GET')
    assert req.result[0]==expected,req.result
    if expected==503:assert req.result[1]['code']=='FREEVIDEO_OFFLINE'
print('FreeVideo offline/timeout regression passed')
