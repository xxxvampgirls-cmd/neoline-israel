"""Regression checks for real engine telemetry and finished-video filtering."""
import ast, json, tempfile, sys
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path.cwd()))
import direct81 as d
state={}
d.progress_event(state,{'event':'encoding_start'})
assert state['phase']=='encoding' and 'done' not in state
d.progress_event(state,{'event':'sampling_progress','completed_steps':2,'total':8,'block':12,'blocks':50})
assert state['done']==2 and state['block']==12
d.progress_event(state,{'event':'step','step':3,'total':8,'remaining_seconds':65})
assert state['done']==3 and state['remaining_seconds']==65 and 'block' not in state
d.progress_event(state,{'event':'decode_progress','done':20,'total':240})
assert state['phase']=='decode' and state['unit']=='кадров' and 'remaining_seconds' not in state
d.progress_event(state,{'event':'step','step':99,'total':8})
assert 'done' not in state
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    out=root/'video.mp4'
    log=root/'engine.log'
    log.write_text(json.dumps({'event':'encoding_start'})+'\n')
    worker=out.with_suffix('.engine.log')
    worker.write_text('\n'.join(json.dumps(e) for e in [
      {'event':'sampling_progress','completed_steps':3,'total':8},
      {'event':'frame_preview','serial':3,'frames':2,'frame_width':100,'frame_height':80,'step':3,'total':8}
    ])+'\n')
    import os,time
    now=time.time();os.utime(log,(now-5,now-5))
    (root/'frame-preview.jpg').write_bytes(b'\xff\xd8fixture')
    progress,tail=d.telemetry({'out':out,'log':log},True)
    assert progress['done']==3 and progress['preview']['jpeg']
    assert 'video.engine.log' in tail
    assert 'preview' not in d.telemetry({'out':out,'log':log},False)[0]
    with worker.open('a') as f:f.write('{"event":"frame_preview_clear"}\n')
    assert 'preview' not in d.telemetry({'out':out,'log':log},True)[0]
    # A clean process exit can leave an empty MP4. The monitor, queue and
    # gallery must not disagree or automatically continue as if it succeeded.
    import unittest.mock as mock
    for content,code,stopped,expected in [
        (None,0,False,'error'),
        (b'',0,False,'error'),
        (b'nonempty output fixture',0,False,'finished'),
        (b'partial output',1,False,'error'),
        (b'partial output',0,True,'cancelled'),
    ]:
        if out.exists():out.unlink()
        if content is not None:out.write_bytes(content)
        process=NS(poll=lambda:code,wait=lambda:code)
        job={'id':'same-queued-task','process':process,'out':out,'log':log,
             'started':time.time(),'finished_at':None,'stop':stopped}
        with mock.patch.object(d,'JOB',job),mock.patch.object(d.store,'change') as change:
            assert d.status()['state']=='running'  # not committed to queue history yet
            d.watch(job)
            current=d.status()
            assert current['state']==expected,current
            args=change.call_args.args
            assert args[:2]==(job['id'],expected),args
            assert args[2]['output']==current['expected_output']==str(out)
            if expected=='finished':
                assert current['output']==str(out) and current['uri']==out.as_uri()
            else:
                assert not current['output'] and not current['uri']
            if expected=='error':
                assert args[2]['error'] in current['log']
            if expected=='error' and code==0:
                assert 'непустой MP4' in current['log']
    cache=root/'prepared'/'ready';cache.mkdir(parents=True)
    (cache/'manifest.json').write_text('{"test":true}')
    d.context=lambda *a:(root,[],{})
    p={'engine':str(root),'cache':str(cache),'text':'car','width':1344,'height':768,'seconds':10,'seed':1,'base_steps':8,'refine_steps':3,'two_pass':True}
    assert d.validate([root],p)[-1]==cache.resolve()
    assert d.validate([root],{**p,'live_preview':False})[-1]==cache.resolve()
    try:d.validate([root],{**p,'live_preview':'false'})
    except ValueError:pass
    else:raise AssertionError('Invalid preview flag accepted')
    results=root/'Results';results.mkdir()
    for name in ('ok','running','failed','empty'):
        sub=results/name;sub.mkdir()
        (sub/'video.mp4').write_bytes(b'x' if name!='empty' else b'')
        (sub/'frame-preview.jpg').write_bytes(b'x')
    jobs=[{'state':'running','result':{'output':str(results/'running'/'video.mp4')}},{'state':'error','result':{'output':str(results/'failed'/'video.mp4')}}]
    tree=ast.parse(Path('freevideo_bridge.py').read_text(encoding='utf-8'))
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='archive_scan')
    ns={'Path':Path,'os':os,'json':json,'store':NS(DATA=root,jobs=lambda n:jobs),'cinema':NS(HOME=root/'cinema'),'direct81':NS(JOB=None),'GEN_FIELDS':set()}
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'archive_scan','exec'),ns)
    items=ns['archive_scan'](True)['items']
    assert len(items)==1 and items[0]['path']==str(results/'ok'/'video.mp4'),items
print('Generation monitor, preview flags and completed gallery passed')
