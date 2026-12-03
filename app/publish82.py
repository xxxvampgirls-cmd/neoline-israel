"""Build a release zip and its integrity manifest from this checked-out application."""
import hashlib,json,sys,zipfile
from pathlib import Path
import updater82

def publish(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    archive=out/f'PromptDock_{updater82.VERSION}_Windows.zip'
    root=updater82.ROOT
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(root.rglob('*')):
            if not p.is_file() or p.is_symlink():continue
            rel=p.relative_to(root).as_posix()
            if updater82.allowed(rel):z.write(p,rel)
    manifest={'format':1,'edition':updater82.EDITION,'version':updater82.VERSION,'archive':archive.name,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'size':archive.stat().st_size}
    (out/'promptdock-update.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(archive,manifest)
if __name__=='__main__':publish(sys.argv[1] if len(sys.argv)>1 else 'dist')
