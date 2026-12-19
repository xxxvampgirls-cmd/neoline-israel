"""Experimental direct local FreeVideo CLI runner. No shell or automatic installs."""
import json, os, subprocess, threading, time, uuid, shutil, base64, math, stat
import studio90_store as store
from pathlib import Path

LOCK=threading.Lock()
JOB=None
PREP_JOB=None

def engine_record(root,name='machine.json'):
    try:
        p=Path(root)/name
        if not p.is_file() or p.stat().st_size>4*1024*1024:return {}
        d=json.loads(p.read_text(encoding='utf-8-sig'))
        return d if isinstance(d,dict) else {}
    except (OSError,ValueError):return {}

def recorded_path(root,key,record='machine.json'):
    v=engine_record(root,record).get(key)
    if not isinstance(v,str) or not v or len(v)>2048:return None
    try:
        p=Path(v)
        if not p.is_absolute():p=Path(root)/p
        if str(p).startswith(('\\\\','//')):return None
        p=p.resolve()
        if str(p).startswith(('\\\\','//')):return None
        return p
    except (OSError,ValueError):return None

def recorded_caches(root):
    return list(dict.fromkeys(p for name in ('machine.json','prepared-cache.json') if (p:=recorded_path(root,'cache',name)) is not None))

def external_model_roots():
    # Explicit model-library names only; do not scan an entire disk.
    if os.name!='nt':return []
    roots=[]
    import ctypes
    drive_type=ctypes.windll.kernel32.GetDriveTypeW
    for letter in 'CDEFGHIJKLMNOPQRSTUVWXYZ':
        if drive_type(letter+':\\')!=3:continue
        for name in ('H3-Data','H3-Models'):
            p=Path(letter+':\\')/name
            try:
                if p.is_dir():roots.append(p.resolve())
            except OSError:pass
    return list(dict.fromkeys(roots))

def external_cache_check(cache,data):
    if data.get('precision') not in ('fp8','int8','bf16') or not data.get('linears'):
        raise ValueError('Это не подтверждённый формат видеокэша FreeVideo.')
    groups=data.get('groups')
    if not isinstance(groups,list) or not 1<len(groups)<=4096:raise ValueError('В манифесте нет полного списка групп видеовесов.')
    seen=set()
    for row in groups:
        if not isinstance(row,dict):raise ValueError('Неверная группа весов.')
        group=row.get('group');name=row.get('file')
        if not isinstance(group,str) or not group or group in seen or not isinstance(name,str) or name!=group+'.safetensors':
            raise ValueError('Неверный путь или повтор группы весов.')
        p=cache/name
        if not p.resolve().is_relative_to(cache) or not p.is_file() or not p.stat().st_size:raise ValueError('Отсутствует файл видеовесов: '+name)
        seen.add(group)
    if 'root' not in seen or not any(x.startswith('blocks/') for x in seen):raise ValueError('Отсутствуют основные группы видеовесов.')

def external_manifests():
    # Bounded metadata-only scan; never open tensor weights.
    from collections import deque
    found=[];todo=deque((p,0) for p in external_model_roots());visited=set()
    deadline=time.monotonic()+12
    while todo and len(visited)<4000 and time.monotonic()<deadline:
        p,depth=todo.popleft()
        if p in visited:continue
        visited.add(p)
        try:
            if (p/'manifest.json').is_file():found.append(p)
            if depth>=10:continue
            with os.scandir(p) as entries:
                for i,x in enumerate(entries):
                    if i>=4000 or time.monotonic()>=deadline:break
                    if x.name.startswith('.') or x.name.lower() in ('venv','envs','python','node_modules','__pycache__','results','output'):continue
                    q=Path(x.path)
                    if x.is_dir(follow_symlinks=False) and not (hasattr(q,'is_junction') and q.is_junction()):todo.append((q,depth+1))
        except OSError:continue
    return found

def cache_manifest(cache,root):
    """Structural readiness only; engine validates actual model contents."""
    cache=Path(cache).resolve();root=Path(root).resolve()
    external=cache in recorded_caches(root)
    library=not cache.is_relative_to(root) and not external and any(cache.is_relative_to(p) for p in external_model_roots())
    if not cache.is_relative_to(root) and not external and not library:raise ValueError('Кэш должен находиться внутри движка, H3-Data/H3-Models или быть указан в его конфигурации.')
    if cache==root or not cache.is_dir():raise ValueError('Папка подготовленного кэша не найдена.')
    p=cache/'manifest.json'
    if not p.is_file():raise ValueError('Кэш не подготовлен: отсутствует manifest.json. Файлы не удалены.')
    try:
        p.resolve().relative_to(cache)
        if p.stat().st_size>16*1024*1024:raise ValueError('manifest.json слишком большой')
        data=json.loads(p.read_text(encoding='utf-8-sig'))
        if not isinstance(data,dict) or not data:raise ValueError('Пустой или неверный манифест')
    except (OSError,ValueError) as e:raise ValueError('Не удалось прочитать manifest.json: '+str(e)) from e
    if library and not external and not cache.is_relative_to(root):external_cache_check(cache,data)
    return data

def discover_caches(root,include_external=True):
    ready=[];incomplete=[];seen=set()
    def inspect(p,depth):
        try:
            p=p.resolve()
            if p in seen:return str(p) in ready
            seen.add(p)
            if len(seen)>2000:return False
            if (p/'manifest.json').is_file():
                cache_manifest(p,root);ready.append(str(p));return True
            if depth>0 and p.is_dir():
                children=[]
                for x in sorted(p.iterdir())[:1000]:
                    if x.is_dir() and not x.is_symlink() and not (hasattr(x,'is_junction') and x.is_junction()):children.append(x)
                if children:
                    found=False
                    for x in children:found=inspect(x,depth-1) or found
                    if found:return True
            cache_manifest(p,root)
        except (ValueError,OSError) as e:incomplete.append({'path':str(p),'reason':str(e)})
        return False
    # The installer selects the exact hardware-specific cache in machine.json.
    for p in recorded_caches(root):inspect(p,0)
    # Official packages use prepared/edge-<revision>/<variant>/cache/manifest.json.
    for folder in (root/'prepared',root/'cache'):
        if not folder.is_dir():continue
        if (folder/'manifest.json').is_file():inspect(folder,0);continue
        try:
            for p in sorted(folder.iterdir())[:1000]:
                if p.is_dir():inspect(p,3 if p.name.startswith(('edge-','promptdock-')) else 1)
        except OSError:pass
    if include_external:
        for p in external_manifests():inspect(p,0)
    return list(dict.fromkeys(ready)),incomplete

def engines(roots,include_external=True):
    rows=[]
    for root in roots:
        p=root/'envs'/'unified'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
        if not p.is_file():continue
        if not (root/'models').is_dir():continue
        caches,incomplete=discover_caches(root,include_external)
        configured=recorded_caches(root)
        preferred=next((str(x) for x in configured if str(x) in caches),'')
        paths={}
        for key in ('base','checkpoint','model_root'):
            value=recorded_path(root,key)
            if value is not None and value.exists():paths[key]=str(value)
        rows.append({'root':str(root),'python':str(p),'caches':caches,'incomplete_caches':incomplete,'preferred_cache':preferred,'configured_models':paths,'external_roots':[str(p) for p in external_model_roots()]})
    return rows

def selected(roots, value):
    for root in roots:
        if str(root)!=value:continue
        py=root/'envs'/'unified'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
        if py.is_file() and (root/'models').is_dir():return root,py
    raise ValueError('Engine not found. Refresh installations.')

def context(roots, value):
    root,py=selected(roots,value)
    env=os.environ.copy();env['FREEVIDEO_HOME']=str(root);env['PYTHONUTF8']='1';env['HF_HUB_OFFLINE']='1';env['TRANSFORMERS_OFFLINE']='1'
    env.pop('PROMPTDOCK_BOOT_TOKEN',None)
    comfy=root.parent/'ComfyUI'
    if comfy.is_dir():env['FREEVIDEO_COMFY_ROOT']=str(comfy)
    for key,var in (('model_root','FREEVIDEO_MODEL_ROOT'),('vdn_root','FREEVIDEO_VDN_ROOT'),('comfy_root','FREEVIDEO_COMFY_ROOT'),('comfy_python','FREEVIDEO_COMFY_PYTHON'),('encoder_model_root','FREEVIDEO_ENCODER_MODEL_ROOT')):
        value=recorded_path(root,key)
        if value is not None and value.exists():env[var]=str(value)
    # Use the installed environment, not a guessed source revision.
    cmd=[str(py),'-B','-X','utf8','-c','from freevideo_engine.cli import main; main()']
    return root,cmd,env

def probe(roots,value):
    root,cmd,env=context(roots,value)
    p=subprocess.run(cmd+['generate','--help'],cwd=str(root),env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    txt=p.stdout.decode('utf-8','replace');required=['--cache','--prompt-file','--out','--width','--height','--seconds','--seed','--base-steps','--refine-steps','--two-pass','--no-two-pass']
    return {'ok':p.returncode==0 and all(s in txt for s in required),'message':txt[-4000:],'help':txt}

def validate(roots,p):
    required={'engine','cache','text','width','height','seconds','seed','base_steps','refine_steps','two_pass'}
    if not isinstance(p,dict) or not required.issubset(p) or set(p)-required-{'live_preview'} or type(p.get('live_preview',True)) is not bool:raise ValueError('Invalid job fields')
    if not isinstance(p['text'],str) or not p['text'].strip() or len(p['text'])>40000:raise ValueError('Invalid prompt')
    for k,lo,hi in [('width',256,4096),('height',256,4096),('seconds',1,120),('seed',0,4294967295),('base_steps',1,32),('refine_steps',1,31)]:
        if type(p[k])!=int or not lo<=p[k]<=hi:raise ValueError('Invalid '+k)
    if type(p['two_pass'])!=bool or p['width']%32 or p['height']%32:raise ValueError('Invalid dimensions or pass setting')
    root,cmd,env=context(roots,p['engine']);cache=Path(p['cache']).resolve()
    # A prepared cache must already exist under the detected engine installation.
    cache_manifest(cache,root)
    return root,cmd,env,cache

def generation_install_args(root,helptext):
    """Use the same installed model/encoder paths as the official managed CLI."""
    root=Path(root)
    machine=engine_record(root)
    extra=[]
    for key,flag,kind in (('base','--base','path'),('checkpoint','--checkpoint','path'),('comfy_python','--encoder-python','file'),('comfy_root','--encoder-root','dir'),('model_paths','--model-paths','file')):
        value=recorded_path(root,key)
        if key=='model_paths' and (value is None or not value.is_file()):
            fallback=root/'encoder-paths.yaml'
            if fallback.is_file():value=fallback.resolve()
        if flag not in helptext:
            alias={'--encoder-python':'--comfy-python','--encoder-root':'--comfy-root'}.get(flag)
            if not alias or alias not in helptext:continue
            flag=alias
        if value is not None and ((kind=='file' and value.is_file()) or (kind=='dir' and value.is_dir()) or (kind=='path' and value.exists())):
            extra.extend([flag,str(value)])
    encoder=machine.get('encoder')
    if isinstance(encoder,str) and encoder and Path(encoder).name==encoder and '--encoder' in helptext:extra.extend(['--encoder',encoder])
    return extra

def start(roots,p,job_id=None):
    global JOB
    root,cmd,env,cache=validate(roots,p)
    with LOCK:
        if prepare_running():raise ValueError('Дождитесь подготовки модели.')
        if JOB and JOB['process'].poll() is None:raise ValueError('A direct job is already running')
        test=probe(roots,p['engine'])
        if not test['ok']:raise ValueError('Installed CLI does not match supported arguments: '+test['message'][-500:])
        outbase=store.DATA/'Results'
        out=outbase/time.strftime('%Y-%m-%d')/uuid.uuid4().hex;out.mkdir(parents=True)
        text=out/'prompt.txt';text.write_text(p['text'],encoding='utf-8');result=out/'video.mp4'
        (out/'video.json').write_text(json.dumps({'text':p['text'],**{k:p[k] for k in ('width','height','seconds','seed','base_steps','refine_steps','two_pass')},'live_preview':p.get('live_preview',True)},ensure_ascii=False),encoding='utf-8')
        env['PYTHONUNBUFFERED']='1'
        env['FREEVIDEO_FRAME_PREVIEW']='1' if p.get('live_preview',True) else '0'
        args=cmd+['generate','--cache',str(cache),'--prompt-file',str(text),'--out',str(result)]+generation_install_args(root,test['help'])
        for k in ('width','height','seconds','seed','base_steps','refine_steps'):args.extend(['--'+k.replace('_','-'),str(p[k])])
        args.append('--two-pass' if p['two_pass'] else '--no-two-pass')
        job_id=job_id or store.add(p,'starting')
        store.change(job_id,'starting',{'output':str(result)})
        try:
            with (out/'engine.log').open('wb') as f:
                process=subprocess.Popen(args,cwd=str(root),env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except Exception as e:
            store.change(job_id,'error',{'error':str(e)});raise
        JOB={'process':process,'out':result,'log':out/'engine.log','started':time.time(),'id':job_id,'stop':False,'finished_at':None}
        store.change(job_id,'running',{'output':str(result),'pid':process.pid})
        threading.Thread(target=watch,args=(JOB,),daemon=True).start()
        return {'started':True,'pid':process.pid,'output':str(result)}

PHASES={
 'compute_device':('device','Выбор вычислительного устройства'),
 'encoding_start':('encoding','Кодирование промпта'),
 'encoder_load_start':('encoding','Загрузка текстового энкодера'),
 'encoder_compute_start':('encoding','Кодирование текста'),
 'encoder_complete':('encoding','Промпт готов'),
 'conditioning_cache_hit':('encoding','Используется кэш промпта'),
 'video_start':('load','Загрузка видеомодели'),
 'loaded':('load','Видеомодель загружена'),
 'sampling_start':('sampling','Подготовка семплирования'),
 'sampling_prepare':('sampling','Подготовка GPU и первого шага'),
 'sampling_progress':('sampling','Генерация кадров'),
 'step':('sampling','Генерация кадров'),
 'first_pass_reused':('sampling','Используется первый проход'),
 'latent_upscale':('sampling','Увеличение разрешения перед вторым проходом'),
 'latent_upscaler_prepare':('load','Подготовка апскейлера'),
 'sample_finalize':('finalize','Сохранение латентов'),
 'decode_phase':('decode','Декодирование видео и звука'),
 'decode_progress':('decode','Декодирование кадров'),
 'decode_resume':('decode','Повторное декодирование'),
 'resource_retry':('recovery','Повтор с другой раскладкой памяти'),
 'model_load_phase':('load','Загрузка видеовесов'),
 'prepared_blocks':('load','Загрузка блоков видеомодели'),
 'work_progress':('work','Подготовка данных'),
}
def progress_event(state,e):
    if not isinstance(e,dict):return
    name=e.get('event')
    if name=='frame_preview_clear':state.pop('preview',None);return
    if name=='frame_preview':
        fields={k:e.get(k) for k in ('serial','frames','frame_width','frame_height','duration_ms','step','total')}
        if all(type(fields[k]) is int for k in ('serial','frames','frame_width','frame_height')) and 1<=fields['frames']<=16 and 1<=fields['frame_width']<=336 and 1<=fields['frame_height']<=2048:state['preview']=fields
        return
    if name=='encoder_phase':
        state.update(phase='encoding',label='Подготовка и кодирование текста',event=name)
        for key in ('done','total','unit','block','blocks','remaining_seconds'):state.pop(key,None)
        return
    if name=='sampling_plan':
        state['plan']={k:e.get(k) for k in ('enabled','base_steps','refine_steps')};return
    if not isinstance(name,str) or name not in PHASES:return
    phase,label=PHASES[name];state.update(phase=phase,label=label,event=name)
    if phase=='device':state['device']=str(e.get('name',''))[:120]
    if phase=='recovery':state.pop('preview',None)
    for key in ('done','total','unit','block','blocks','remaining_seconds'):state.pop(key,None)
    if phase=='sampling':
        done=e.get('completed_steps',e.get('step') if name=='step' else None);total=e.get('total');unit='шагов'
    elif name=='prepared_blocks':done=e.get('blocks');total=e.get('total');unit='блоков'
    else:done=e.get('done');total=e.get('total');unit='кадров' if phase=='decode' else str(e.get('unit') or 'ед.')[:24]
    if type(done) is int and type(total) is int and 0<=done<=total and total>0:state.update(done=done,total=total,unit=unit)
    block,blocks=e.get('block'),e.get('blocks')
    if type(block) is int and type(blocks) is int and 1<=block<=blocks:state.update(block=block,blocks=blocks)
    remaining=e.get('remaining_seconds')
    if phase=='sampling' and type(remaining) in (int,float) and math.isfinite(remaining) and remaining>=0:state['remaining_seconds']=round(remaining)

def log_tail(p,limit):
    try:
        with p.open('rb') as f:
            start=max(0,p.stat().st_size-limit);f.seek(start);raw=f.read(limit)
        if start and b'\n' in raw:raw=raw.split(b'\n',1)[1]
        return raw.decode('utf-8','replace')
    except OSError:return ''

def telemetry(job,running):
    out=job['out'];state={};logs=[]
    for p in (job['log'],out.with_suffix('.encoding.log'),out.with_suffix('.engine.log')):
        try:logs.append((p.stat().st_mtime_ns,p))
        except OSError:pass
    tails=[]
    for _,p in sorted(logs,key=lambda x:x[0]):
        text=log_tail(p,256*1024)
        tails.append(p.name+'\n'+text[-9000:])
        for line in text.splitlines():
            if not line.lstrip().startswith('{'):continue
            try:progress_event(state,json.loads(line))
            except (ValueError,TypeError):continue
    picture=out.parent/'frame-preview.jpg'
    meta=state.get('preview')
    if running and meta:
        try:
            if picture.resolve().parent!=out.parent.resolve() or not 0<picture.stat().st_size<=2*1024*1024:raise ValueError('invalid preview')
            raw=picture.read_bytes()
            if len(raw)>2*1024*1024 or not raw.startswith(b'\xff\xd8'):raise ValueError('invalid JPEG')
            meta['jpeg']=base64.b64encode(raw).decode('ascii')
        except (OSError,ValueError):state.pop('preview',None)
    else:state.pop('preview',None)
    return state,'\n\n'.join(tails)[-27000:]

def terminal_result(job,code):
    """Use one completion rule for the monitor and persistent queue."""
    if job.get('stop'):return 'cancelled',''
    if code!=0:return 'error',f'FreeVideo завершился с кодом {code}.'
    try:
        result=job['out'].stat()
        if stat.S_ISREG(result.st_mode) and result.st_size>0:return 'finished',''
    except OSError:pass
    return 'error','FreeVideo завершился, но не создал непустой MP4. Настройки задания сохранены; проверьте журнал и повторите запуск.'

def status():
    job=JOB
    if job is None:return {'state':'idle'}
    code=job['process'].poll();path=job['out']
    state,error=('running','') if code is None or not job.get('finished_at') else terminal_result(job,code)
    progress,tail=telemetry(job,code is None)
    if error:tail=(tail+'\n\n'+error).strip()
    end=job.get('finished_at') or time.time()
    return {'id':job['id'],'state':state,'code':code,'output':str(path) if state=='finished' else '', 'expected_output':str(path),'uri':path.as_uri() if state=='finished' else '', 'log':tail,'seconds':round(end-job['started']),'progress':progress}

def watch(job):
    code=job['process'].wait()
    state,error=terminal_result(job,code)
    result={'output':str(job['out']),'code':code}
    if error:result['error']=error
    try:store.change(job['id'],state,result)
    finally:job['finished_at']=time.time()

def stop():
    with LOCK:
        if not JOB or JOB['process'].poll() is not None:raise ValueError('No active direct job')
        JOB['stop']=True
        try:
            if os.name=='nt':
                # Only the tree rooted in our own still-running child; never kill by executable name.
                tool=Path(os.environ.get('SystemRoot',r'C:\\Windows'))/'System32'/'taskkill.exe'
                p=subprocess.run([str(tool),'/PID',str(JOB['process'].pid),'/T','/F'],capture_output=True,timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                if p.returncode and JOB['process'].poll() is None:raise ValueError('Не удалось остановить дерево процесса FreeVideo.')
            else:JOB['process'].terminate()
        except Exception:
            JOB['stop']=False;raise
        return {'ok':True}

def prepare_running():
    j=PREP_JOB
    return bool(j and j['process'].poll() is None)

def model_candidates(roots,engine):
    root,_=selected(roots,engine)
    paths=[*external_model_roots(),root/'models',root.parent/'ComfyUI'/'models']
    configured=recorded_path(root,'model_root')
    if configured and configured.is_dir():paths.insert(0,configured)
    files=[];folders=[];seen=set();count=0;truncated=False
    for base in paths:
        if not base.is_dir():continue
        for parent,dirs,names in os.walk(base,followlinks=False):
            dirs[:]=[d for d in sorted(dirs) if not d.startswith('.') and not (Path(parent)/d).is_symlink() and not (hasattr(Path(parent)/d,'is_junction') and (Path(parent)/d).is_junction())]
            for name in sorted(names):
                count+=1
                if count>15000 or len(files)>=500:truncated=True;break
                p=Path(parent)/name
                if p.suffix.lower()!='.safetensors' or not p.is_file():continue
                try:
                    p=p.resolve()
                    if p in seen:continue
                    seen.add(p);files.append({'path':str(p),'bytes':p.stat().st_size})
                except OSError:continue
            if any(x in names for x in ('config.json','model_index.json')) or any(x.lower().endswith('.safetensors') for x in names):
                folders.append(str(Path(parent).resolve()))
            if truncated:break
        if truncated:break
    return {'files':files,'folders':list(dict.fromkeys(folders))[:500],'free_bytes':shutil.disk_usage(root).free,'truncated':truncated,'external_roots':[str(p) for p in external_model_roots()]}

def model_path(value,optional=False,checkpoint=False):
    if optional and value=='':return None
    if not isinstance(value,str) or not 0<len(value)<=2048 or value.startswith(('\\\\','//')):raise ValueError('Укажите локальный абсолютный путь к модели.')
    p=Path(value)
    if not p.is_absolute():raise ValueError('Укажите абсолютный путь к модели.')
    p=p.resolve()
    if str(p).startswith(('\\\\','//')):raise ValueError('Сетевые пути не поддерживаются.')
    if not p.exists():raise ValueError('Файл или папка модели не найдены: '+str(p))
    if checkpoint or p.is_file():
        if not p.is_file() or p.suffix.lower()!='.safetensors' or not p.stat().st_size:raise ValueError('Выберите непустой локальный файл .safetensors: '+str(p))
    elif not p.is_dir():raise ValueError('Неверный путь к модели.')
    return p

def preparation_args(roots,p):
    if not isinstance(p,dict) or set(p)!={'engine','base','checkpoint','bf16_source'}:raise ValueError('Неверные параметры подготовки.')
    root,cmd,env=context(roots,p['engine'])
    base=model_path(p['base']);configured=recorded_path(root,'checkpoint')
    raw=p['checkpoint'];checkpoint=model_path(raw,checkpoint=not (configured and configured.is_dir() and isinstance(raw,str) and raw==str(configured)));bf16=model_path(p['bf16_source'],optional=True)
    if base==checkpoint:raise ValueError('Базовая модель и checkpoint должны быть выбраны отдельно.')
    free=shutil.disk_usage(root).free
    if free<5*1024**3:raise ValueError('На диске меньше 5 ГБ. Подготовка остановлена; необходимо освободить место.')
    return root,cmd,env,base,checkpoint,bf16,free

def prepare_start(roots,p):
    global PREP_JOB
    root,cmd,env,base,checkpoint,bf16,free=preparation_args(roots,p)
    with LOCK:
        if prepare_running():raise ValueError('Подготовка уже выполняется.')
        if JOB and JOB['process'].poll() is None:raise ValueError('Сначала завершите генерацию.')
        check=subprocess.run(cmd+['prepare','--help'],cwd=str(root),env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        helptext=check.stdout.decode('utf-8','replace')
        if check.returncode or not all(k in helptext for k in ('--base','--checkpoint','--cache-root')) or (bf16 and '--bf16-source' not in helptext):raise ValueError('Установленный CLI не поддерживает требуемые параметры prepare.')
        parent=root/'prepared'
        if parent.is_symlink() or (hasattr(parent,'is_junction') and parent.is_junction()) or not parent.resolve().is_relative_to(root.resolve()):raise ValueError('Небезопасная папка подготовленных моделей.')
        parent.mkdir(exist_ok=True)
        dest=parent/('promptdock-'+uuid.uuid4().hex);dest.mkdir()
        logdir=store.DATA/'Preparation';logdir.mkdir(parents=True,exist_ok=True)
        log=logdir/(dest.name+'.log')
        args=cmd+['prepare','--base',str(base),'--checkpoint',str(checkpoint),'--cache-root',str(dest)]
        if bf16:args.extend(['--bf16-source',str(bf16)])
        with log.open('wb') as f:process=subprocess.Popen(args,cwd=str(root),env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        PREP_JOB={'process':process,'dest':dest,'root':root,'log':log,'started':time.time()}
        return {'state':'running','folder':str(dest),'log_path':str(log),'free_bytes':free}

def prepare_status():
    j=PREP_JOB
    if not j:return {'state':'idle'}
    code=j['process'].poll();tail=''
    try:
        with j['log'].open('rb') as f:f.seek(max(0,j['log'].stat().st_size-24000));tail=f.read().decode('utf-8','replace')
    except OSError:pass
    ready=[]
    if code==0:
        candidates=[j['dest']]
        try:candidates.extend(x for x in sorted(j['dest'].iterdir())[:100] if x.is_dir())
        except OSError:pass
        for x in candidates:
            try:cache_manifest(x,j['root'])
            except (ValueError,OSError):continue
            ready.append(str(x.resolve()))
    state='running' if code is None else 'finished' if code==0 and ready else 'error'
    return {'state':state,'code':code,'caches':ready,'folder':str(j['dest']),'log_path':str(j['log']),'log':tail,'seconds':round(time.time()-j['started']),'free_bytes':shutil.disk_usage(j['root']).free}
