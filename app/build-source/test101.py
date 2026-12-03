"""Offline tests of separation, migration, archive and update package selection."""
import sys,tempfile,hashlib,sqlite3,json,zipfile,os
from pathlib import Path
from contextlib import closing
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import studio90_store as base,studio100_store as lib,studio101_migration as migration,freevideo_bridge as bridge,updater82 as updater
with tempfile.TemporaryDirectory() as d:
    root=Path(d);base.DATA=root/'old';migration.LEGACY=base.DATA/'studio.sqlite3'
    rows=[{'id':str(i),'ru':'Ходьба','en':f'person walking slowly {i}','cat':'Действия'} for i in range(53712)]
    s=lib.call('/library/start',{'count':len(rows),'state':{'scene':'test'}})['id']
    for i in range(0,len(rows),200):lib.call('/library/add',{'id':s,'pack':'oldpack','rows':rows[i:i+200]})
    lib.call('/library/finish',{'id':s});lib.call('/library/ru-set',{'id':'1','text':rows[1]['en'],'value':'Идёт медленно'});base.add({'text':'Old queue'},'queued')
    # SQLite checkpoint before hashing the old database; read-only migration must not alter its contents.
    with closing(base.db()) as c:c.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    digest=hashlib.sha256(migration.LEGACY.read_bytes()).digest()
    base.DATA=root/'new';assert migration.status()['count']==len(rows)
    assert migration.copy()['count']==len(rows);assert migration.status()['occupied'];assert not base.jobs()
    assert lib.call('/library/status',{})['count']==len(rows)
    assert lib.call('/library/ru-get',{'pairs':[['1',rows[1]['en']]]})['values']=={'1':'Идёт медленно'}
    assert hashlib.sha256(migration.LEGACY.read_bytes()).digest()==digest
    try:migration.copy();raise AssertionError('Overwrite accepted')
    except ValueError:pass
    assert lib.call('/library/status',{})['count']==len(rows)
    print('PASS 53,712 rows migrated, old DB unchanged, translations copied, old queue excluded, overwrite blocked')
    # Archive from new results directory even without installed FreeVideo.
    out=base.DATA/'Results'/'sample';out.mkdir(parents=True);(out/'video.mp4').write_bytes(b'test');(out/'prompt.txt').write_text('test',encoding='utf8');bridge.installation_roots=lambda:[]
    a=bridge.archive_scan();assert len(a['items'])==1 and a['items'][0]['prompt']=='test'
    assert bridge.PORT==8776;print('PASS Standalone archive and port')
    # Legacy release tags cannot be consumed, even with high version numbers.
    fn=updater.fetch;updater.fetch=lambda *a,**k:[{'tag_name':'promptdock-v99.0.0','assets':[{'name':'promptdock-update.json'}]}]
    assert not updater.check('xxxvampgirls-cmd/neoline-israel','preview')['available'];updater.fetch=fn
    print('PASS old release channel rejected')
