"""Exercise the installed CLI preparation contract using a fake process."""
import json,sys,tempfile
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
sys.path.insert(0,str(Path.cwd()))
import direct81 as d
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);models=root/'models';models.mkdir()
    base=models/'base';base.mkdir()
    (base/'config.json').write_text('{}')
    checkpoint=models/'checkpoint.safetensors';checkpoint.write_bytes(b'fixture')
    d.store.DATA=root/'data'
    params={'engine':str(root),'base':str(base),'checkpoint':str(checkpoint),'bf16_source':''}
    fake=NS(poll=lambda:None)
    calls=[]
    def start(args,**kw):
        calls.append(args);return fake
    with patch.object(d,'context',return_value=(root,['python','cli'],{})),patch.object(d.shutil,'disk_usage',return_value=NS(free=50*1024**3)),patch.object(d.subprocess,'run',return_value=NS(returncode=0,stdout=b'--base --checkpoint --cache-root --bf16-source')),patch.object(d.subprocess,'Popen',side_effect=start):
        result=d.prepare_start([root],params)
        assert result['state']=='running'
        assert calls[0][:3]==['python','cli','prepare']
        dest=Path(result['folder'])
        assert dest.parent==root/'prepared' and dest.name.startswith('promptdock-')
        assert calls[0][3:]==['--base',str(base),'--checkpoint',str(checkpoint),'--cache-root',str(dest)]
        assert d.prepare_running() and d.prepare_status()['state']=='running'
        try:d.prepare_start([root],params)
        except ValueError:pass
        else:raise AssertionError('Concurrent prepare accepted')
        fake.poll=lambda:0
        assert d.prepare_status()['state']=='error'
        ready=dest/'edge-example';ready.mkdir()
        (ready/'manifest.json').write_text(json.dumps({'fixture':True}))
        assert d.prepare_status()['state']=='finished'
        assert d.discover_caches(root)[0]==[str(ready.resolve())]
        assert checkpoint.read_bytes()==b'fixture'
        for bad in ('missing.safetensors','relative.safetensors',str(base)):
            try:d.preparation_args([root],{**params,'checkpoint':bad})
            except ValueError:pass
            else:raise AssertionError('Invalid checkpoint accepted')
    with patch.object(d,'context',return_value=(root,['python','cli'],{})),patch.object(d.shutil,'disk_usage',return_value=NS(free=1024)):
        try:d.preparation_args([root],params)
        except ValueError:pass
        else:raise AssertionError('Low disk space accepted')
print('Local prepare CLI contract and cache validation passed')
