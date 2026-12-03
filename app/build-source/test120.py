import sys, tempfile, os, pathlib, json, io, time, subprocess, urllib.request, urllib.error, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
ROOT=pathlib.Path(__file__).resolve().parents[1]
class Cinema(unittest.TestCase):
    def test_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            t=pathlib.Path(tmp); env=dict(os.environ,LOCALAPPDATA=tmp,PROMPTDOCK_BOOT_TOKEN='testtoken_abcdefghijklmnopqrstuvwxyz123456789')
            fake=t/'blender';fake.write_text('#!/usr/bin/env python3\nimport sys,pathlib\nif "--version" in sys.argv: print("Blender 4.5.0");sys.exit(0)\np=pathlib.Path(sys.argv[-1]).parent\n(p/"reference.mp4").write_bytes(b"\\x00\\x00\\x00\\x18ftypisom"+b"test")\nprint("Fra: 2")\n');fake.chmod(0o700)
            proc=subprocess.Popen([sys.executable,str(ROOT/'freevideo_bridge.py')],env=env,cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            base='http://127.0.0.1:8796';token=env['PROMPTDOCK_BOOT_TOKEN']
            def req(path,p=None,auth=True,binary=False):
                h={'Authorization':'Bearer '+token} if auth else {}
                if p is not None:h['Content-Type']='application/octet-stream' if binary else 'application/json'
                r=urllib.request.Request(base+path,data=p if binary else (json.dumps(p).encode() if p is not None else None),headers=h)
                with urllib.request.urlopen(r,timeout=8) as f:return f.read() if binary and p is None else json.loads(f.read())
            try:
                for i in range(60):
                    try:r=req('/launcher/ping');break
                    except OSError:time.sleep(.1)
                self.assertEqual(r['version'],'12.0.1');self.assertEqual(req('/3d/cinema/status')['state'],'idle')
                with self.assertRaises(urllib.error.HTTPError) as e:req('/3d/cinema/status',auth=False)
                self.assertEqual(e.exception.code,403)
                matrix=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
                d={'format':'PD-Cinema-Mesh-1','width':1280,'height':720,'fps':24,'frames':2,'meshes':[{'name':'Triangle','color':[.4,.5,.6],'vertices':[0,0,0,1,0,0,0,1,0],'indices':[0,1,2],'matrices':[matrix]}],'camera':[{'matrix':matrix,'focal':50}]*2}
                bad={**d,'frames':99999}
                with self.assertRaises(urllib.error.HTTPError):req('/3d/cinema/start',{'blender':str(fake),'scene':bad})
                j=req('/3d/cinema/start',{'blender':str(fake),'scene':d});self.assertEqual(j['state'],'running')
                for i in range(40):
                    a=req('/3d/cinema/status')
                    if a['state']!='running':break
                    time.sleep(.1)
                self.assertEqual(a['state'],'finished');self.assertEqual(req('/3d/cinema/video/'+j['id'],binary=True)[4:8],b'ftyp')
                meta=json.dumps({'ext':'mp4','ru':'тест','en':'test'}).encode();vid=b'\x00\x00\x00\x18ftypisomtest';r=req('/3d/cinema/reference',len(meta).to_bytes(4,'big')+meta+vid,binary=True)
                self.assertFalse(r['submitted']);self.assertEqual(pathlib.Path(r['path']).read_bytes(),vid);self.assertIn('PromptDockCinema12',r['path']);self.assertEqual((pathlib.Path(r['folder'])/'prompt_RU.txt').read_text(encoding='utf-8'),'тест')
                self.assertFalse((t/'PromptDockStudio11').exists());print('Mock render, video read, reference save and isolated data: OK')
            finally:
                proc.terminate();proc.wait(timeout=8)
if __name__=='__main__':unittest.main()
