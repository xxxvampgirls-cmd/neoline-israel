"""Offline integration tests; no actual third-party downloads/GPU/Windows execution."""
import base64, hashlib, io, json, os, sys, tarfile, tempfile, threading, urllib.request, urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as td:
    os.environ['LOCALAPPDATA']=td
    import studio11_assets as a
    import freevideo_bridge as bridge
    def archive(files):
        b=io.BytesIO()
        with tarfile.open(fileobj=b,mode='w:gz') as t:
            for p,v in files.items():
                m=tarfile.TarInfo('package/'+p);m.size=len(v);t.addfile(m,io.BytesIO(v))
        return b.getvalue()
    npm=archive({'build/three.module.js':b'// fixture','examples/jsm/loaders/GLTFLoader.js':b'// fixture','LICENSE':b'fixture'})
    pose=archive({'vision_bundle.mjs':b'// fixture','wasm/vision_wasm_internal.wasm':b'wasm fixture'})
    gltf=json.dumps({'asset':{'version':'2.0'},'buffers':[{'uri':'chair.bin'}],'images':[{'uri':'textures/diffuse.png'}]}).encode()
    sample=b'glTF'+b'fixture'
    data={'https://registry.npmjs.org/three/0.170.0':{'version':'0.170.0','dist':{'tarball':'https://registry.npmjs.org/three/-/three-0.170.0.tgz','integrity':'sha512-'+base64.b64encode(hashlib.sha512(npm).digest()).decode()}},'https://registry.npmjs.org/@mediapipe%2ftasks-vision/0.10.14':{'version':'0.10.14','dist':{'tarball':'https://registry.npmjs.org/@mediapipe/tasks-vision/-/tasks-vision-0.10.14.tgz','integrity':'sha512-'+base64.b64encode(hashlib.sha512(pose).digest()).decode()}},'https://api.polyhaven.com/assets?t=models':{'chair':{'name':'Chair','tags':['chair'],'thumbnail_url':'https://cdn.polyhaven.com/asset_img/thumbs/chair.png'}},'https://api.polyhaven.com/files/chair':{'gltf':{'1k':{'gltf':{'url':'https://dl.polyhaven.org/chair.gltf','size':len(gltf),'md5':hashlib.md5(gltf).hexdigest(),'include':{'chair.bin':'https://dl.polyhaven.org/chair.bin','textures/diffuse.png':'https://dl.polyhaven.org/tex.png'}}}}}}
    raw={'https://registry.npmjs.org/three/-/three-0.170.0.tgz':npm,'https://registry.npmjs.org/@mediapipe/tasks-vision/-/tasks-vision-0.10.14.tgz':pose,'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task':b'model','https://dl.polyhaven.org/chair.gltf':gltf,'https://dl.polyhaven.org/chair.bin':b'bin','https://dl.polyhaven.org/tex.png':b'tex','https://cdn.polyhaven.com/asset_img/thumbs/chair.png':b'RIFF1234WEBPfixture','https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/CesiumMan/glTF-Binary/CesiumMan.glb':sample}
    a.get_json=lambda url:data[url]
    a.fetch=lambda url,limit=a.MAX:raw[url]
    assert not a.ready()
    assert a.install()['ready'] and a.ready()
    assert a.install_pose()['ready'] and a.pose_ready()
    assert len(a.catalog())==1
    r=a.download('poly','chair','1k');assert (a.MODELS/r['key']/'textures/diffuse.png').read_bytes()==b'tex'
    assert 'thumb' in r and a.download('poly','chair','1k')==r
    assert a.download('sample','CesiumMan','1k')['license'].startswith('CC BY')
    assert len(a.installed())==2
    for p in ('../bad','C:/bad','/bad','a/../../bad','a\\b'):
        try:a.safe_path(p)
        except ValueError:pass
        else:raise AssertionError(p)
    for url in ('http://registry.npmjs.org/a','https://localhost/a','https://registry.npmjs.org@evil.test/a'):
        try:a.checked(url)
        except ValueError:pass
        else:raise AssertionError(url)
    # API and static server on real loopback; uses a random token and ephemeral port.
    server=bridge.ThreadingHTTPServer(('127.0.0.1',0),bridge.Handler)
    th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
    base='http://127.0.0.1:'+str(server.server_port)
    def request(path,auth=False,body=None):
        h={'Host':'127.0.0.1:8786'}
        if auth:h['Authorization']='Bearer '+bridge.TOKEN
        if body is not None:h['Content-Type']='application/json'
        req=urllib.request.Request(base+path,headers=h,data=json.dumps(body).encode() if body is not None else None)
        try:
            with urllib.request.urlopen(req,timeout=4) as r:return r.status,r.read()
        except urllib.error.HTTPError as e:return e.code,e.read()
    assert request('/3d/')[0]==200
    assert request('/3d/embed/')[0]==200
    for path,expected in [('/3d/',True),('/3d/embed/',False)]:
        with urllib.request.urlopen(urllib.request.Request(base+path,headers={'Host':'127.0.0.1:8786'}),timeout=4) as r:
            assert ('frame-ancestors' in r.headers['Content-Security-Policy'])==expected
            assert r.headers['Cache-Control']=='no-store'
    assert request('/3d/studio11.js')[0]==200
    assert request('/3d/status')[0]==403
    assert json.loads(request('/3d/status',True)[1])['ready']
    assert request('/3d/download',False,{'source':'poly','id':'chair','quality':'1k'})[0]==403
    assert request('/3d/models/poly-chair-1k/chair.gltf')[0]==200
    assert request('/3d/models/../studio.sqlite3')[0]==400
    assert request('/3d/pose/wasm/vision_wasm_internal.wasm')[0]==200
    server.shutdown();server.server_close()
    print('PASS: install integrity fixture, MediaPipe fixture, catalog, glTF sidecars, cache, sample, path validation, HTTP authentication and static routes.')
