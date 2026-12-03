"""Local Blender worker. Only validated data is passed to a fixed bundled script."""
import json, math, os, re, shutil, subprocess, threading, time, uuid
from pathlib import Path
from studio90_store import DATA
ROOT=Path(__file__).resolve().parent
HOME=DATA/'Cinema'; LOCK=threading.RLock(); JOB=None
MAX_VIDEO=200*1024*1024

def candidates():
    paths=[]
    if shutil.which('blender'): paths.append(Path(shutil.which('blender')))
    for k in ('ProgramFiles','ProgramFiles(x86)','LOCALAPPDATA'):
        if os.environ.get(k):
            base=Path(os.environ[k])
            for p in (base/'Blender Foundation',base/'Programs'/'Blender Foundation'):
                if p.is_dir():paths.extend(sorted(p.glob('Blender*/blender.exe'),reverse=True))
    for drive in 'CDEFGHIJKLMNOPQRSTUVWXYZ':
        if os.name=='nt':
            base=Path(drive+':/')
            paths.extend([base/'Blender'/'blender.exe',base/'AI'/'Blender'/'blender.exe'])
    return list(dict.fromkeys(str(p.resolve()) for p in paths if p.is_file()))

def executable(value):
    p=Path(value).expanduser().resolve()
    if p.name.lower() not in ('blender','blender.exe') or not p.is_file():raise ValueError('Укажите существующий blender.exe')
    if str(p).startswith(('\\\\','//')):raise ValueError('Use a local Blender installation')
    r=subprocess.run([str(p),'--version'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=15,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    ver=r.stdout.decode('utf-8','replace').splitlines()[0] if r.stdout else ''
    if r.returncode or not re.match(r'Blender [4-9]\.',ver):raise ValueError('Требуется Blender 4.x или новее: '+ver[:120])
    return p,ver

def numbers(v,n,limit=1e6):
    return isinstance(v,list) and len(v)==n and all(type(x) in (int,float) and math.isfinite(x) and abs(x)<=limit for x in v)

def validate(d):
    if not isinstance(d,dict) or d.get('format')!='PD-Cinema-Mesh-1':raise ValueError('Unknown scene format')
    fps,w,h,n=[d.get(k) for k in ('fps','width','height','frames')]
    if type(fps)!=int or fps not in (12,24,30) or (w,h) not in ((960,540),(540,960),(768,768),(1280,720),(720,1280)) or type(n)!=int or not 1<=n<=fps*30:raise ValueError('Render limit: 30 seconds; supported sizes only')
    meshes=d.get('meshes');cam=d.get('camera')
    if type(w)!=int or type(h)!=int or not isinstance(meshes,list) or not 1<=len(meshes)<=250 or not isinstance(cam,list) or len(cam)!=n:raise ValueError('Invalid scene tracks')
    verts=0;faces=0
    for m in meshes:
        if not isinstance(m,dict) or not isinstance(m.get('name'),str) or len(m['name'])>120 or not numbers(m.get('color'),3,1):raise ValueError('Invalid mesh')
        v,i,t=m.get('vertices'),m.get('indices'),m.get('matrices')
        if not isinstance(v,list) or len(v)%3 or not 9<=len(v)<=300000 or not numbers(v,len(v),10000):raise ValueError('Invalid vertices')
        if not isinstance(i,list) or len(i)%3 or not 3<=len(i)<=600000 or any(type(x)!=int or not 0<=x<len(v)//3 for x in i):raise ValueError('Invalid indices')
        if not isinstance(t,list) or len(t) not in (1,n) or not all(numbers(x,16,100000) for x in t):raise ValueError('Invalid mesh motion')
        verts+=len(v)//3;faces+=len(i)//3
        if verts>200000 or faces>400000:raise ValueError('Scene is too large for blockout export')
    if not all(isinstance(x,dict) and numbers(x.get('matrix'),16,100000) and type(x.get('focal')) in (int,float) and 10<=x['focal']<=200 for x in cam):raise ValueError('Invalid camera')
    return d

def status():
    with LOCK:
        if not JOB:return {'state':'idle','candidates':candidates()}
        j=JOB;code=j['process'].poll();p=j['folder'];out=p/'reference.mp4'
        try:
            with (p/'blender.log').open('rb') as f:f.seek(max(0,(p/'blender.log').stat().st_size-5000));log=f.read().decode('utf-8','replace')
        except OSError:log=''
        frames=re.findall(r'Fra:\s*(\d+)',log);frame=int(frames[-1]) if frames else 0
        state='running' if code is None else 'cancelled' if j.get('stop') else 'finished' if code==0 and out.is_file() and out.stat().st_size>0 else 'error'
        return {'state':state,'id':j['id'],'frame':frame,'frames':j['frames'],'log':log,'folder':str(p),'candidates':candidates()}

def start(p):
    global JOB
    with LOCK:
        if JOB and JOB['process'].poll() is None:raise ValueError('Blender уже работает')
        exe,ver=executable(p.get('blender',''));d=validate(p.get('scene'))
        uid=uuid.uuid4().hex;folder=HOME/'Renders'/uid;folder.mkdir(parents=True)
        source=folder/'scene.json';source.write_text(json.dumps(d,allow_nan=False,separators=(',',':')),encoding='utf-8')
        cmd=[str(exe),'--background','--factory-startup','--disable-autoexec','--python-exit-code','2','--python',str(ROOT/'studio120_blender.py'),'--',str(source)]
        with (folder/'blender.log').open('wb') as f:proc=subprocess.Popen(cmd,cwd=str(folder),stdout=f,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        JOB={'id':uid,'folder':folder,'frames':d['frames'],'process':proc,'stop':False}
        return {'state':'running','id':uid,'version':ver,'frames':d['frames']}

def stop():
    with LOCK:
        if not JOB or JOB['process'].poll() is not None:raise ValueError('Нет активного рендера')
        JOB['stop']=True;JOB['process'].terminate();return {'ok':True}

def render_file(uid):
    if not re.fullmatch('[a-f0-9]{32}',uid):raise ValueError('Invalid render ID')
    p=HOME/'Renders'/uid/'reference.mp4'
    if not p.resolve().is_relative_to(HOME.resolve()) or not p.is_file() or not 0<p.stat().st_size<=MAX_VIDEO:raise ValueError('Video unavailable or exceeds limit')
    if JOB and JOB['id']==uid and status()['state']!='finished':raise ValueError('Render is not finished')
    return p

def save_reference(meta, stream, n):
    if not 0<n<=MAX_VIDEO:raise ValueError('Reference limit 200 MB')
    ext=meta.get('ext');ru=meta.get('ru','');en=meta.get('en','')
    if ext not in ('mp4','webm') or not all(isinstance(s,str) and len(s)<=40000 for s in (ru,en)):raise ValueError('Invalid reference metadata')
    uid=uuid.uuid4().hex;folder=HOME/'References'/uid;folder.mkdir(parents=True)
    p=folder/('reference.'+ext)
    try:
        with p.open('wb') as f:
            first=stream.read(min(32,n));left=n-len(first)
            if (ext=='mp4' and first[4:8]!=b'ftyp') or (ext=='webm' and first[:4]!=b'\x1a\x45\xdf\xa3'):raise ValueError('Invalid video header')
            f.write(first)
            while left:
                b=stream.read(min(left,262144))
                if not b:raise ValueError('Incomplete video')
                f.write(b);left-=len(b)
        (folder/'prompt_RU.txt').write_text(ru,encoding='utf-8');(folder/'prompt_EN.txt').write_text(en,encoding='utf-8')
        (folder/'manifest.json').write_text(json.dumps({'format':'PD-Reference-1','video':p.name,'created':time.time(),'kind':'previsualization','submitted':False},ensure_ascii=False),encoding='utf-8')
    except Exception:
        shutil.rmtree(folder);raise
    return {'id':uid,'path':str(p),'folder':str(folder),'submitted':False}
