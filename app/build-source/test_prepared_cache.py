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
