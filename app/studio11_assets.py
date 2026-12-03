"""Opt-in local 3D assets: pinned npm release, Poly Haven API, cached files."""
import base64, hashlib, io, json, mimetypes, os, re, shutil, tarfile, tempfile, threading, urllib.request
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit, unquote, quote
from studio90_store import DATA
ROOT=Path(__file__).resolve().parent
HOME=DATA/'3D'; VENDOR=HOME/'three'; MODELS=HOME/'models'; VERSION='0.170.0'
LOCK=threading.Lock(); MAX=200*1024*1024
HOSTS={'registry.npmjs.org','api.polyhaven.com','dl.polyhaven.org','raw.githubusercontent.com','storage.googleapis.com','cdn.polyhaven.com'}

def checked(url):
    u=urlsplit(url)
    if u.scheme!='https' or u.hostname not in HOSTS or u.username or u.password or u.port not in (None,443):raise ValueError('Недоверенный источник')
    return url
class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return super().redirect_request(req,fp,code,msg,headers,checked(newurl))
OPENER=urllib.request.build_opener(Redirect())
def fetch(url,limit=MAX):
    req=urllib.request.Request(checked(url),headers={'User-Agent':'PromptDock-3D-Studio/11.0'})
    with OPENER.open(req,timeout=45) as f:
        checked(f.geturl()); data=f.read(limit+1)
        if len(data)>limit:raise ValueError('Файл превышает лимит загрузки')
        return data
def get_json(url):return json.loads(fetch(url,12*1024*1024))
def safe_path(p):
    if not isinstance(p,str) or not p or len(p)>300 or '\\' in p or ':' in p or any(x in ('','.','..') for x in p.split('/')) or p.startswith('/') or any(ord(x)<32 for x in p):raise ValueError('Недопустимый путь ресурса')
    return PurePosixPath(p)
def atomic_json(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf-8');os.replace(tmp,path)
def ready():return (VENDOR/'build/three.module.js').is_file() and (VENDOR/'examples/jsm/loaders/GLTFLoader.js').is_file() and (VENDOR/'LICENSE').is_file()
def install():
    with LOCK:
        if ready():return {'ready':True,'version':VERSION}
        meta=get_json('https://registry.npmjs.org/three/'+VERSION)
        if meta.get('version')!=VERSION:raise ValueError('Unexpected npm version')
        dist=meta['dist'];url='https://registry.npmjs.org/three/-/three-'+VERSION+'.tgz'
        if dist.get('tarball')!=url:raise ValueError('Unexpected tarball')
        raw=fetch(url,40*1024*1024);actual='sha512-'+base64.b64encode(hashlib.sha512(raw).digest()).decode()
        if actual!=dist.get('integrity'):raise ValueError('npm integrity mismatch')
        HOME.mkdir(parents=True,exist_ok=True); stage=Path(tempfile.mkdtemp(dir=HOME));total=0
        try:
            with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
                for m in t:
                    if not m.isfile() or not m.name.startswith('package/'):continue
                    p=m.name[8:]
                    if not (p.startswith(('build/','examples/jsm/')) or p=='LICENSE'):continue
                    dest=stage.joinpath(*safe_path(p).parts);total+=m.size
                    if total>MAX:raise ValueError('npm unpack limit')
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    with t.extractfile(m) as src, dest.open('wb') as out:shutil.copyfileobj(src,out)
            if not (stage/'build/three.module.js').is_file() or not (stage/'examples/jsm/loaders/GLTFLoader.js').is_file() or not (stage/'LICENSE').is_file():raise ValueError('Incomplete package')
            if VENDOR.exists():shutil.rmtree(VENDOR)
            stage.rename(VENDOR)
        finally:
            if stage.exists():shutil.rmtree(stage)
        return {'ready':True,'version':VERSION}
def identifier(s):
    if not isinstance(s,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',s):raise ValueError('Invalid asset ID')
    return s
def installed():
    rows=[]
    if MODELS.is_dir():
        for f in MODELS.glob('*/manifest.json'):
            try:
                j=json.loads(f.read_text(encoding='utf-8'));p=f.parent.joinpath(*safe_path(j['entry']).parts)
                if p.is_file():rows.append(j)
            except (ValueError,OSError,KeyError):pass
    return rows
SAMPLE={'id':'CesiumMan','name':'Cesium Man · персонаж с анимацией','source':'Khronos / Cesium','license':'CC BY 4.0; логотип Cesium','page':'https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CesiumMan','entry':'CesiumMan.glb'}
def catalog():
    data=get_json('https://api.polyhaven.com/assets?t=models');rows=[]
    for key,v in data.items():
        try:
            identifier(key)
            if not isinstance(v,dict):continue
            rows.append({'id':key,'name':str(v.get('name',key))[:150],'tags':v.get('tags',[]),'categories':v.get('categories',[]),'source':'Poly Haven','license':'CC0','page':'https://polyhaven.com/a/'+key,'thumb':v.get('thumbnail_url','') if str(v.get('thumbnail_url','')).startswith('https://cdn.polyhaven.com/') else ''})
        except ValueError:continue
    atomic_json(HOME/'catalog.json',rows);return rows

def record_download(rec, dest, remaining):
    if isinstance(rec,str):rec={'url':rec}
    if not isinstance(rec,dict):raise ValueError('Invalid file record')
    raw=fetch(rec['url'],remaining)
    if 'size' in rec and int(rec['size'])!=len(raw):raise ValueError('File size mismatch')
    md5=rec.get('md5')
    if md5 and hashlib.md5(raw).hexdigest().lower()!=str(md5).lower():raise ValueError('File checksum mismatch')
    dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw);return len(raw)
def download(source,id,quality):
    identifier(id)
    if source not in ('sample','poly') or quality not in ('1k','2k','4k'):raise ValueError('Invalid asset request')
    key=source+'-'+id+('-'+quality if source=='poly' else '')
    with LOCK:
        for row in installed():
            if row.get('key')==key:return row
        MODELS.mkdir(parents=True,exist_ok=True);stage=Path(tempfile.mkdtemp(dir=HOME));used=0
        try:
            if source=='sample':
                if id!='CesiumMan':raise ValueError('Unknown sample')
                info=dict(SAMPLE); raw=fetch('https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/CesiumMan/glTF-Binary/CesiumMan.glb',MAX)
                if raw[:4]!=b'glTF':raise ValueError('Invalid GLB')
                (stage/info['entry']).write_bytes(raw);used=len(raw)
            else:
                j=get_json('https://api.polyhaven.com/files/'+id); group=j['gltf'];q=group.get(quality)
                if not q:raise ValueError('Выбранное качество недоступно')
                rec=q['gltf'];entry=unquote(urlsplit(rec['url']).path.rsplit('/',1)[-1]);safe_path(entry)
                used+=record_download(rec,stage/entry,MAX-used)
                for path,r in rec.get('include',{}).items():
                    used+=record_download(r,stage.joinpath(*safe_path(path).parts),MAX-used)
                g=json.loads((stage/entry).read_text(encoding='utf-8'))
                for part in g.get('buffers',[])+g.get('images',[]):
                    uri=part.get('uri')
                    if uri and not uri.startswith('data:'):
                        path=safe_path(unquote(uri))
                        if not stage.joinpath(*path.parts).is_file():raise ValueError('Не найден зависимый файл: '+uri)
                info={'id':id,'name':id.replace('_',' '),'source':'Poly Haven','license':'CC0','page':'https://polyhaven.com/a/'+id,'entry':entry}
            info.update(key=key,size=used,url='/3d/models/'+key+'/'+quote(info['entry']))
            if source=='poly':
                try:
                    row=next((x for x in json.loads((HOME/'catalog.json').read_text(encoding='utf-8')) if x['id']==id),{})
                    thumb=row.get('thumb','')
                    if thumb and urlsplit(thumb).hostname=='cdn.polyhaven.com':
                        data=fetch(thumb,2*1024*1024)
                        if data[:4]==b'RIFF' and data[8:12]==b'WEBP':
                            (stage/'thumbnail.webp').write_bytes(data);info['thumb']='/3d/models/'+key+'/thumbnail.webp'
                except Exception:pass
            atomic_json(stage/'manifest.json',info);target=MODELS/key
            if target.exists():raise ValueError('Incomplete previous asset folder; remove manually: '+str(target))
            stage.rename(target);return info
        finally:
            if stage.exists():shutil.rmtree(stage)
POSE=HOME/'pose'
POSE_VERSION='0.10.14'
def pose_ready():return (POSE/'vision_bundle.mjs').is_file() and (POSE/'pose_landmarker_lite.task').is_file() and (POSE/'wasm/vision_wasm_internal.wasm').is_file()
def install_pose():
    with LOCK:
        if pose_ready():return {'ready':True}
        meta=get_json('https://registry.npmjs.org/@mediapipe%2ftasks-vision/'+POSE_VERSION)
        if meta.get('version')!=POSE_VERSION:raise ValueError('Unexpected MediaPipe version')
        dist=meta['dist'];raw=fetch(dist['tarball'],45*1024*1024)
        if 'sha512-'+base64.b64encode(hashlib.sha512(raw).digest()).decode()!=dist.get('integrity'):raise ValueError('MediaPipe integrity mismatch')
        HOME.mkdir(parents=True,exist_ok=True);stage=Path(tempfile.mkdtemp(dir=HOME));total=0
        try:
            with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
                for m in t:
                    if not m.isfile() or not m.name.startswith('package/'):continue
                    rel=m.name[8:]
                    if rel not in ('vision_bundle.mjs','LICENSE','README.md') and not rel.startswith('wasm/'):continue
                    dest=stage.joinpath(*safe_path(rel).parts);total+=m.size
                    if total>MAX:raise ValueError('MediaPipe unpack limit')
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    with t.extractfile(m) as src,dest.open('wb') as out:shutil.copyfileobj(src,out)
            (stage/'pose_landmarker_lite.task').write_bytes(fetch('https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task',25*1024*1024))
            if not (stage/'vision_bundle.mjs').is_file() or not (stage/'wasm/vision_wasm_internal.wasm').is_file():raise ValueError('Incomplete MediaPipe SDK')
            if POSE.exists():shutil.rmtree(POSE)
            stage.rename(POSE)
        finally:
            if stage.exists():shutil.rmtree(stage)
        return {'ready':True}
def status():
    try:rows=json.loads((HOME/'catalog.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):rows=[]
    return {'ready':ready(),'pose_ready':pose_ready(),'version':VERSION,'installed':installed(),'catalog':rows,'directory':str(HOME)}
def static(handler,path):
    # Public loopback-only static routes; no arbitrary file reads. No CORS, no external navigation.
    if path in ('/3d/','/3d/embed/'):p=ROOT/'studio11.html';base=ROOT
    elif path in ('/3d/studio11.js','/3d/studio11.css','/3d/studio11_boot.js','/3d/studio12_timeline.js','/3d/studio13_previs.js'):p=ROOT/path.rsplit('/',1)[1];base=ROOT
    elif path.startswith('/3d/vendor/'):
        rel=safe_path(unquote(path[len('/3d/vendor/'):]))
        if not str(rel).startswith(('build/','examples/jsm/')):raise ValueError('Invalid vendor path')
        base=VENDOR;p=base.joinpath(*rel.parts)
    elif path.startswith('/3d/pose/'):
        base=POSE;p=base.joinpath(*safe_path(unquote(path[len('/3d/pose/'):])).parts)
        if p.suffix.lower() not in ('.js','.mjs','.wasm','.task'):raise ValueError('Unsupported pose file')
    elif path.startswith('/3d/models/'):
        base=MODELS;p=base.joinpath(*safe_path(unquote(path[len('/3d/models/'):])).parts)
        if p.suffix.lower() not in ('.glb','.gltf','.bin','.png','.jpg','.jpeg','.webp','.ktx2','.gif'):raise ValueError('Unsupported file type')
    else:return False
    if not p.resolve().is_relative_to(base.resolve()) or not p.is_file():handler.reply(404,{'error':'Файл не найден'});return True
    handler.send_response(200);mime={'.js':'text/javascript','.mjs':'text/javascript','.wasm':'application/wasm','.glb':'model/gltf-binary','.gltf':'model/gltf+json'}.get(p.suffix,mimetypes.guess_type(str(p))[0] or 'application/octet-stream');handler.send_header('Content-Type',mime);handler.send_header('Content-Length',str(p.stat().st_size));handler.send_header('X-Content-Type-Options','nosniff');handler.send_header('Cross-Origin-Resource-Policy','same-origin');handler.send_header('Referrer-Policy','no-referrer');handler.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data: https://cdn.polyhaven.com; connect-src 'self' blob: data:; media-src 'self' blob: data:; worker-src 'self' blob:; object-src 'none'; base-uri 'none'"+("" if path=='/3d/embed/' else "; frame-ancestors 'none'"));handler.send_header('Cache-Control','no-store' if path in ('/3d/','/3d/embed/') or p.name in ('studio11.js','studio11_boot.js','studio11.css','studio12_timeline.js','studio13_previs.js') else 'private, max-age=3600');handler.end_headers()
    with p.open('rb') as f:shutil.copyfileobj(f,handler.wfile)
    return True
