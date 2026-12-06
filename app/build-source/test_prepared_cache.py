"""Regression checks for prepared cache discovery, without GPU or model weights."""
import sys,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
import direct81 as d
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    good=root/'prepared'/'ready';good.mkdir(parents=True)
    (good/'manifest.json').write_text(json.dumps({'test':True}),encoding='utf-8')
    bad=root/'prepared'/'edge-da37681f5a1f7015';bad.mkdir()
    corrupt=root/'prepared'/'corrupt';corrupt.mkdir()
    (corrupt/'manifest.json').write_text('{bad',encoding='utf-8')
    empty=root/'cache'/'empty';empty.mkdir(parents=True)
    (empty/'manifest.json').write_text('{}',encoding='utf-8')
    ready,incomplete=d.discover_caches(root)
    assert ready==[str(good.resolve())],ready
    assert len(incomplete)==3,incomplete
    assert 'manifest.json' in next(x['reason'] for x in incomplete if x['path']==str(bad))
    assert d.cache_manifest(good,root)=={'test':True}
    for p in (bad,corrupt,empty,root,root.parent):
        try:d.cache_manifest(p,root)
        except ValueError:pass
        else:raise AssertionError('Invalid cache accepted: '+str(p))
    assert bad.exists() and corrupt.exists()
    d.context=lambda *args:(root,[],{})
    args={'engine':str(root),'cache':str(bad),'text':'test','width':768,'height':768,'seconds':8,'seed':1,'base_steps':8,'refine_steps':4,'two_pass':False}
    try:d.validate([root],args)
    except ValueError as e:assert 'manifest.json' in str(e)
    else:raise AssertionError('Invalid job accepted')
    args['cache']=str(good)
    assert d.validate([root],args)[-1]==good.resolve()
print('Prepared cache discovery and preflight passed')

from unittest.mock import patch
with tempfile.TemporaryDirectory() as tmp:
    top=Path(tmp);root=top/'engine';root.mkdir()
    library=top/'H3-Data';library.mkdir()
    cache=library/'prepared'/'edge-model'/'variant'/'cache';cache.mkdir(parents=True)
    (cache/'blocks').mkdir()
    manifest={'precision':'fp8','linears':{'fixture':1},'groups':[{'group':'root','file':'root.safetensors'},{'group':'blocks/00','file':'blocks/00.safetensors'}]}
    (cache/'manifest.json').write_text(json.dumps(manifest))
    (cache/'root.safetensors').write_bytes(b'fixture')
    with patch.object(d,'external_model_roots',return_value=[library]):
        assert not d.discover_caches(root)[0]
        (cache/'blocks'/'00.safetensors').write_bytes(b'fixture')
        assert d.discover_caches(root)[0]==[str(cache.resolve())]
        assert d.cache_manifest(cache,root)['precision']=='fp8'
        other=library/'image';other.mkdir();(other/'manifest.json').write_text('{"precision":"int8"}')
        assert d.discover_caches(root)[0]==[str(cache.resolve())]
        (root/'machine.json').write_text(json.dumps({'cache':str(cache)}))
        assert d.recorded_caches(root)==[cache.resolve()]
print('External H3 cache discovery and missing weight checks passed')

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    py=root/'envs'/'unified'/('Scripts/python.exe' if d.os.name=='nt' else 'bin/python')
    py.parent.mkdir(parents=True);py.touch()
    (root/'models').mkdir()
    (root/'encoder-paths.yaml').write_text('fixture')
    enc=root/'encoder';enc.mkdir()
    (root/'machine.json').write_text(json.dumps({'comfy_python':str(py),'comfy_root':str(enc),'model_paths':str(root/'encoder-paths.yaml'),'encoder':'qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors'}))
    with patch.object(d,'external_manifests',side_effect=AssertionError('unexpected deep scan')):
        assert d.selected([root],str(root))==(root,py)
        assert d.engines([root],False)[0]['root']==str(root)
    args=d.generation_install_args(root,'--encoder-python --encoder-root --model-paths --encoder')
    assert args==['--encoder-python',str(py),'--encoder-root',str(enc),'--model-paths',str(root/'encoder-paths.yaml'),'--encoder','qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors'],args
print('Quick engine discovery and encoder configuration arguments passed')
