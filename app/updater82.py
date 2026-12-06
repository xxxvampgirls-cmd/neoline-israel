"""Opt-in PromptDock updater. Public GitHub Releases, no credentials or user data sent."""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request, zipfile, traceback
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit, quote
ROOT=Path(__file__).resolve().parent
VERSION='12.0.10'
EDITION='promptdock-cinema12'
TAG_PREFIX='promptdock-cinema12-v'
MAX_ZIP=150*1024*1024
MAX_UNPACK=400*1024*1024
REPO_RE=r'[A-Za-z0-9][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}'
HOSTS={'api.github.com','github.com','release-assets.githubusercontent.com','objects.githubusercontent.com'}
class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        validate_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def validate_url(url):
    u=urlsplit(url)
    if u.scheme!='https' or u.hostname not in HOSTS or u.username or u.password or u.port not in (None,443):raise ValueError('Untrusted download URL')
    return url
OPENER=urllib.request.build_opener(Redirect())
def native_fetch(url,limit,dest=None):
    # Explicit normal Windows transport, independent of FreeVideo Python networking.
    # No alternate proxy, firewall changes, elevation, or disabled TLS checks.
    args=[str(ROOT/'PromptDock.exe'),'--native-fetch',validate_url(url),str(limit),'json' if dest is None else 'binary']
    kw={'stderr':subprocess.PIPE,'timeout':190,'creationflags':getattr(subprocess,'CREATE_NO_WINDOW',0)}
    if dest is None:
        p=subprocess.run(args,stdout=subprocess.PIPE,**kw)
        if p.returncode:raise ValueError('Сетевой модуль Windows: '+p.stderr.decode('utf-8','replace')[:500])
        if len(p.stdout)>limit:raise ValueError('Слишком большой ответ')
        return json.loads(p.stdout)
    with open(dest,'wb') as f:p=subprocess.run(args,stdout=f,**kw)
    if p.returncode:raise ValueError('Сетевой модуль Windows: '+p.stderr.decode('utf-8','replace')[:500])
    n=Path(dest).stat().st_size
    if n>limit:raise ValueError('Слишком большой пакет')
    with open(dest,'rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
    return n,h
def fetch(url,limit,dest=None):
    if os.name=='nt':return native_fetch(url,limit,dest)
    req=urllib.request.Request(validate_url(url),headers={'User-Agent':'PromptDock-Updater/8.2','Accept':'application/json' if dest is None else 'application/octet-stream'})
    with OPENER.open(req,timeout=30) as r:
        validate_url(r.geturl())
        if dest is None:
            data=r.read(limit+1)
            if len(data)>limit:raise ValueError('Response too large')
            return json.loads(data)
        h=hashlib.sha256();n=0
        with open(dest,'wb') as f:
            while True:
                chunk=r.read(256*1024)
                if not chunk:break
                n+=len(chunk)
                if n>limit:raise ValueError('Package too large')
                h.update(chunk);f.write(chunk)
        return n,h.hexdigest()
def version(v):
    if not isinstance(v,str) or not re.fullmatch(r'\d{1,5}\.\d{1,5}\.\d{1,5}',v):raise ValueError('Expected release version X.Y.Z')
    return tuple(map(int,v.split('.')))
def check(repo,channel='stable'):
    if not isinstance(repo,str) or not re.fullmatch(REPO_RE,repo) or any(p in ('.','..') for p in repo.split('/')):raise ValueError('Repository must be owner/name')
    if channel not in ('stable','preview'):raise ValueError('Invalid channel')
    releases=fetch('https://api.github.com/repos/'+repo+'/releases?per_page=20',2*1024*1024)
    if not isinstance(releases,list):raise ValueError('Invalid release response')
    candidates=[]
    for r in releases:
        if r.get('draft') or (r.get('prerelease') and channel=='stable'):continue
        tag=r.get('tag_name','');
        if not tag.startswith(TAG_PREFIX):continue
        v=tag.removeprefix(TAG_PREFIX)
        try: key=version(v)
        except ValueError:continue
        if key<=version(VERSION):continue
        a={x.get('name'):x for x in r.get('assets',[]) if isinstance(x,dict)}
        if 'promptdock-update.json' in a:candidates.append((key,v,tag,r,a))
    if not candidates:return {'available':False,'version':VERSION}
    _,v,tag,r,a=max(candidates,key=lambda x:x[0])
    def asset_url(name):
        if not re.fullmatch(r'[A-Za-z0-9_.-]{1,150}',name) or name not in a:raise ValueError('Missing release asset')
        expected='https://github.com/'+repo+'/releases/download/'+quote(tag,safe='')+'/'+quote(name,safe='')
        actual=a[name].get('browser_download_url','')
        if actual.lower()!=expected.lower():raise ValueError('Asset URL does not match repository and release')
        return expected
    m=fetch(asset_url('promptdock-update.json'),64*1024)
    if m.get('edition')!=EDITION or m.get('version')!=v or m.get('format')!=1 or not re.fullmatch('[a-f0-9]{64}',str(m.get('sha256',''))) or type(m.get('size')) is not int or not 0<m['size']<=MAX_ZIP:raise ValueError('Invalid release manifest')
    url=asset_url(m['archive'])
    return {'available':True,'version':v,'repo':repo,'channel':channel,'url':url,'sha256':m['sha256'],'size':m['size'],'notes':str(r.get('body',''))[:12000],'release':'https://github.com/'+repo+'/releases/tag/'+quote(tag,safe='')}
def allowed(name):
    p=PurePosixPath(name)
    if '\\' in name or ':' in name or p.is_absolute() or any(x in ('','.','..') or x.endswith((' ','.')) or not re.fullmatch(r'[A-Za-z0-9_.-]+',x) or re.fullmatch(r'(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?',x) for x in name.split('/')):return False
    if name=='studio-edition.json':return True
    if len(p.parts)==1:return bool(re.fullmatch(r'(?:PromptDock\.exe|(?:studio|themes|bank|pose|freevideo|direct|updater|publish|update)[A-Za-z0-9_]*\.(?:js|css|html|json|py|cmd)|README[A-Za-z0-9_]*\.txt|Start_FreeVideo_Bridge\.cmd)',name))
    return p.parts[0] in ('media','build-source') and len(p.parts)==2 and p.suffix.lower() in ('.jpg','.jpeg','.png','.webp','.svg','.mp4','.webm','.py','.go','.c','.def','.txt','.json','.def','.yml')
def extract(archive,dest):
    seen=set();total=0
    with zipfile.ZipFile(archive) as z:
        for i in z.infolist():
            if i.is_dir():continue
            n=i.filename
            if not allowed(n) or n.lower() in seen or ((i.external_attr>>16)&0o170000)==0o120000:raise ValueError('Unsafe or unsupported archive path: '+n)
            seen.add(n.lower());total+=i.file_size
            if total>MAX_UNPACK or len(seen)>10000:raise ValueError('Archive exceeds limit')
            p=dest/n;p.parent.mkdir(parents=True,exist_ok=True)
            with z.open(i) as src,p.open('wb') as dst:shutil.copyfileobj(src,dst,256*1024)
    if not {'promptdock.exe','studio.html','freevideo_bridge.py','updater82.py','studio-edition.json'}.issubset(seen):raise ValueError('Incomplete update package')
    if json.loads((dest/'studio-edition.json').read_text(encoding='utf-8')).get('edition')!=EDITION:raise ValueError('Wrong edition')
    return sorted(str(p.relative_to(dest)).replace(os.sep,'/') for p in dest.rglob('*') if p.is_file())
def safe_path(root,name):
    if not allowed(name):raise ValueError('Invalid file path')
    p=root/name
    if not p.resolve().is_relative_to(root.resolve()):raise ValueError('Path outside installation')
    for x in [p,*p.parents]:
        if x==root:break
        if x.is_symlink() or (hasattr(x,'is_junction') and x.is_junction()):raise ValueError('Linked installation path')
    return p
DOWNLOAD_PROGRESS=None
def progress():
    p=DOWNLOAD_PROGRESS
    if p is None:return {'active':False}
    path,total,phase=p
    try:n=path.stat().st_size
    except OSError:n=0
    return {'active':True,'bytes':min(n,total),'total':total,'phase':phase}
def stage_folder():
    base=ROOT/'.promptdock-updates';base.mkdir(exist_ok=True)
    if base.is_symlink() or base.resolve().parent!=ROOT.resolve() or (hasattr(base,'is_junction') and base.is_junction()):raise ValueError('Unsafe update directory')
    folder=Path(tempfile.mkdtemp(prefix='stage-',dir=base));dest=folder/'files';dest.mkdir()
    return folder,folder/'release.zip',dest
def finish_stage(info,archive,dest,n,h):
    global DOWNLOAD_PROGRESS
    if n!=info['size'] or h!=info['sha256']:raise ValueError('SHA-256 или размер не совпадает. Установка отменена.')
    DOWNLOAD_PROGRESS=(archive,info['size'],'verify')
    names=extract(archive,dest)
    if json.loads((dest/'studio-edition.json').read_text(encoding='utf-8')).get('version')!=info['version']:raise ValueError('Версия пакета не совпадает с манифестом.')
    archive.unlink();return names
def stage(info):
    global DOWNLOAD_PROGRESS
    folder,archive,dest=stage_folder()
    try:
        DOWNLOAD_PROGRESS=(archive,info['size'],'download')
        n,h=fetch(info['url'],info['size'],archive)
        return folder,finish_stage(info,archive,dest,n,h)
    except Exception:shutil.rmtree(folder,ignore_errors=True);raise
    finally:DOWNLOAD_PROGRESS=None
def stage_local(m,stream,size):
    global DOWNLOAD_PROGRESS
    if not isinstance(m,dict) or m.get('edition')!=EDITION or m.get('format')!=1 or not isinstance(m.get('version'),str):raise ValueError('Неверный манифест Cinema 12.')
    v=m['version']
    if version(v)<=version(VERSION):raise ValueError('Выберите пакет новее установленной версии.')
    if m.get('archive')!=f'PromptDock_{v}_Windows.zip' or type(m.get('size')) is not int or not 0<size<=MAX_ZIP or m['size']!=size or not re.fullmatch('[a-f0-9]{64}',str(m.get('sha256',''))):raise ValueError('Неверный размер, имя или SHA-256 пакета.')
    folder,archive,dest=stage_folder()
    try:
        DOWNLOAD_PROGRESS=(archive,size,'local')
        h=hashlib.sha256();n=0
        with archive.open('wb') as f:
            while n<size:
                chunk=stream.read(min(256*1024,size-n))
                if not chunk:raise ValueError('Неполный файл.')
                n+=len(chunk);h.update(chunk);f.write(chunk)
        finish_stage(m,archive,dest,n,h.hexdigest())
        return folder,{'available':True,'version':v,'size':size,'notes':'Локальный пакет: SHA-256 совпадает с выбранным манифестом.','local':True}
    except Exception:shutil.rmtree(folder,ignore_errors=True);raise
    finally:DOWNLOAD_PROGRESS=None
def replace_file(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.pd-',dir=dst.parent);os.close(fd)
    try:
        shutil.copy2(src,tmp)
        deadline=time.monotonic()+15
        while True:
            try:os.replace(tmp,dst);break
            except OSError as e:
                if os.name!='nt' or getattr(e,'winerror',None) not in (5,32,33) or time.monotonic()>=deadline:raise
                time.sleep(.5)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def install(root,folder,names):
    root=root.resolve();backup=folder/'backup';backup.mkdir(exist_ok=False);old=[];new=[];changed=[]
    # Back up all originals before touching any file.
    for n in names:
        p=safe_path(root,n)
        if p.exists():
            q=backup/n;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q);old.append(n)
        else:new.append(n)
    (folder/'journal.json').write_text(json.dumps({'old':old,'new':new,'from':VERSION}),encoding='utf-8')
    try:
        for n in names:
            replace_file(folder/'files'/n,safe_path(root,n));changed.append(n)
    except Exception:
        for n in reversed(changed):
            if n in old:replace_file(backup/n,safe_path(root,n))
            else:safe_path(root,n).unlink(missing_ok=True)
        raise
    return backup
def restore(root,folder):
    j=json.loads((folder/'journal.json').read_text(encoding='utf-8'));root=root.resolve()
    for n in j['old']:replace_file(folder/'backup'/n,safe_path(root,n))
    for n in j['new']:safe_path(root,n).unlink(missing_ok=True)
def last_backup(root):
    candidates=[p for p in (root/'.promptdock-updates').glob('stage-*') if (p/'installed.ok').is_file() and (p/'journal.json').is_file() and not (p/'restored.ok').exists()]
    return max(candidates,key=lambda p:p.stat().st_mtime) if candidates else None
def wait_exit(pid):
    if os.name!='nt':return
    import ctypes
    k=ctypes.windll.kernel32;k.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32];k.OpenProcess.restype=ctypes.c_void_p;k.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_uint32];k.CloseHandle.argtypes=[ctypes.c_void_p]
    h=k.OpenProcess(0x00100000,False,pid)
    if h:
        try:
            if k.WaitForSingleObject(h,60000)!=0:raise RuntimeError('Bridge did not stop')
        finally:k.CloseHandle(h)
def launch_helper(folder,action):
    # Copy helper outside files being replaced, then wait for the old bridge to exit.
    helper=folder/('helper-'+str(time.time_ns())+'.py');shutil.copy2(__file__,helper)
    args=[sys.executable,str(helper),'--apply',str(ROOT),str(folder),str(os.getpid()),action]
    kw={'creationflags':0x08000000} if os.name=='nt' else {'start_new_session':True}
    result=ROOT/'.promptdock-updates'/'last-result.json'
    result.write_text(json.dumps({'ok':False,'pending':True,'action':action,'message':'Update helper starting'}),encoding='utf-8')
    try:
        with (folder/'update.log').open('a',encoding='utf-8') as log:subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=log,stderr=log,**kw)
    except Exception as e:
        result.write_text(json.dumps({'ok':False,'action':action,'message':str(e)}),encoding='utf-8');raise
if __name__=='__main__' and len(sys.argv)==6 and sys.argv[1]=='--apply':
    root,folder=Path(sys.argv[2]),Path(sys.argv[3]);action=sys.argv[5]
    result=root/'.promptdock-updates'/'last-result.json'
    try:
        wait_exit(int(sys.argv[4]))
        if action=='install':
            names=[str(p.relative_to(folder/'files')).replace(os.sep,'/') for p in (folder/'files').rglob('*') if p.is_file()]
            install(root,folder,names);(folder/'installed.ok').touch()
        elif action=='restore':restore(root,folder);(folder/'restored.ok').touch()
        else:raise ValueError('Invalid update action')
        installed_version=json.loads((root/'studio-edition.json').read_text(encoding='utf-8'))['version']
        result.write_text(json.dumps({'ok':True,'action':action,'version':installed_version,'message':'Completed'}),encoding='utf-8')
    except Exception as e:
        result.write_text(json.dumps({'ok':False,'message':str(e)}),encoding='utf-8');raise
    finally:
        if os.name=='nt':
            try:subprocess.Popen([str(root/'PromptDock.exe')],cwd=str(root),stdin=subprocess.DEVNULL)
            except OSError as e:
                data=json.loads(result.read_text(encoding='utf-8'));data['restart_error']=str(e);result.write_text(json.dumps(data),encoding='utf-8');traceback.print_exc()
