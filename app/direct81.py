"""Experimental direct local FreeVideo CLI runner. No shell or automatic installs."""
import json, os, subprocess, threading, time, uuid
import studio90_store as store
from pathlib import Path

LOCK=threading.Lock()
JOB=None

def engines(roots):
    rows=[]
    for root in roots:
        p=root/'envs'/'unified'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
        if not p.is_file():continue
        if not (root/'models').is_dir():continue
        caches=[]
        for folder in [root/'prepared',root/'cache']:
            if folder.is_dir():
                try:caches.extend(str(x) for x in list(folder.iterdir())[:100] if x.is_dir())
                except OSError:pass
        rows.append({'root':str(root),'python':str(p),'caches':caches})
    return rows

def selected(roots, value):
    for e in engines(roots):
        if e['root']==value:return Path(value),Path(e['python'])
    raise ValueError('Engine not found. Refresh installations.')

def context(roots, value):
    root,py=selected(roots,value)
    env=os.environ.copy();env['FREEVIDEO_HOME']=str(root);env['PYTHONUTF8']='1';env['HF_HUB_OFFLINE']='1';env['TRANSFORMERS_OFFLINE']='1'
    env.pop('PROMPTDOCK_BOOT_TOKEN',None)
    comfy=root.parent/'ComfyUI'
    if comfy.is_dir():env['FREEVIDEO_COMFY_ROOT']=str(comfy)
    # Use the installed environment, not a guessed source revision.
    cmd=[str(py),'-B','-X','utf8','-c','from freevideo_engine.cli import main; main()']
    return root,cmd,env

def probe(roots,value):
    root,cmd,env=context(roots,value)
    p=subprocess.run(cmd+['generate','--help'],cwd=str(root),env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    txt=p.stdout.decode('utf-8','replace');required=['--cache','--prompt-file','--out','--width','--height','--seconds','--seed','--base-steps','--refine-steps','--two-pass','--no-two-pass']
    return {'ok':p.returncode==0 and all(s in txt for s in required),'message':txt[-4000:]}

def validate(roots,p):
    if not isinstance(p,dict) or set(p)!={'engine','cache','text','width','height','seconds','seed','base_steps','refine_steps','two_pass'}:raise ValueError('Invalid job fields')
    if not isinstance(p['text'],str) or not p['text'].strip() or len(p['text'])>40000:raise ValueError('Invalid prompt')
    for k,lo,hi in [('width',256,4096),('height',256,4096),('seconds',1,120),('seed',0,4294967295),('base_steps',1,32),('refine_steps',1,31)]:
        if type(p[k])!=int or not lo<=p[k]<=hi:raise ValueError('Invalid '+k)
    if type(p['two_pass'])!=bool or p['width']%32 or p['height']%32:raise ValueError('Invalid dimensions or pass setting')
    root,cmd,env=context(roots,p['engine']);cache=Path(p['cache']).resolve()
    # A prepared cache must already exist under the detected engine installation.
    cache.relative_to(root.resolve())
    if not cache.is_dir() or cache==root.resolve():raise ValueError('Select an existing prepared model cache')
    return root,cmd,env,cache

def start(roots,p,job_id=None):
    global JOB
    root,cmd,env,cache=validate(roots,p)
    with LOCK:
        if JOB and JOB['process'].poll() is None:raise ValueError('A direct job is already running')
        test=probe(roots,p['engine'])
        if not test['ok']:raise ValueError('Installed CLI does not match supported arguments: '+test['message'][-500:])
        outbase=store.DATA/'Results'
        out=outbase/time.strftime('%Y-%m-%d')/uuid.uuid4().hex;out.mkdir(parents=True)
        text=out/'prompt.txt';text.write_text(p['text'],encoding='utf-8');result=out/'video.mp4'
        (out/'video.json').write_text(json.dumps({'text':p['text'],**{k:p[k] for k in ('width','height','seconds','seed','base_steps','refine_steps','two_pass')}},ensure_ascii=False),encoding='utf-8')
        args=cmd+['generate','--cache',str(cache),'--prompt-file',str(text),'--out',str(result)]
        for k in ('width','height','seconds','seed','base_steps','refine_steps'):args.extend(['--'+k.replace('_','-'),str(p[k])])
        args.append('--two-pass' if p['two_pass'] else '--no-two-pass')
        job_id=job_id or store.add(p,'starting')
        store.change(job_id,'starting',{'output':str(result)})
        try:
            with (out/'engine.log').open('wb') as f:
                process=subprocess.Popen(args,cwd=str(root),env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except Exception as e:
            store.change(job_id,'error',{'error':str(e)});raise
        JOB={'process':process,'out':result,'log':out/'engine.log','started':time.time(),'id':job_id,'stop':False}
        store.change(job_id,'running',{'output':str(result),'pid':process.pid})
        threading.Thread(target=watch,args=(JOB,),daemon=True).start()
        return {'started':True,'pid':process.pid,'output':str(result)}

def status():
    job=JOB
    if job is None:return {'state':'idle'}
    code=job['process'].poll();path=job['out'];log=job['log']
    try:
        with log.open('rb') as f:f.seek(max(0,log.stat().st_size-16000));tail=f.read().decode('utf-8','replace')
    except OSError:tail=''
    return {'state':'running' if code is None else 'cancelled' if job.get('stop') else 'finished' if code==0 and path.is_file() else 'error','code':code,'output':str(path),'uri':path.as_uri() if path.is_file() and code==0 else '', 'log':tail,'seconds':round(time.time()-job['started'])}


def watch(job):
    code=job['process'].wait()
    state='cancelled' if job['stop'] else 'finished' if code==0 and job['out'].is_file() else 'error'
    store.change(job['id'],state,{'output':str(job['out']),'code':code})

def stop():
    with LOCK:
        if not JOB or JOB['process'].poll() is not None:raise ValueError('No active direct job')
        JOB['stop']=True
        JOB['process'].terminate()
        return {'ok':True}
