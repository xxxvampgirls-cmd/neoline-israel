"""Read-only legacy snapshot migration into a fresh Standalone library."""
import os, sqlite3, json, time, uuid
from pathlib import Path
from contextlib import closing
import studio90_store as store
import studio100_store as libstore
LEGACY=Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.local'/'share')/'PromptDockStudio11'/'Data'/'studio.sqlite3'

def source():
    if not LEGACY.is_file():raise ValueError('Старая SQLite-копия не найдена. Экспортируйте резервную копию в старой программе.')
    if LEGACY.resolve()==(store.DATA/'studio.sqlite3').resolve():raise ValueError('Source and destination must differ')
    c=sqlite3.connect(LEGACY.resolve().as_uri()+'?mode=ro',uri=True,timeout=5)
    c.row_factory=sqlite3.Row
    c.execute('PRAGMA query_only=ON')
    return c

def snapshot(c):
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='library_snapshots'").fetchone():return None
    return c.execute('SELECT id,created,expected,state FROM library_snapshots WHERE complete=1 ORDER BY created DESC LIMIT 1').fetchone()

def status():
    with closing(libstore.connect()) as dest:
        occupied=bool(dest.execute('SELECT 1 FROM library_snapshots LIMIT 1').fetchone())
    if not LEGACY.is_file():return {'available':False,'occupied':occupied,'path':str(LEGACY)}
    with closing(source()) as c:
        s=snapshot(c)
        return {'available':bool(s),'occupied':occupied,'count':s['expected'] if s else 0,'path':str(LEGACY)}

def copy():
    with closing(source()) as old, closing(libstore.connect()) as new:
        old.execute('BEGIN')
        s=snapshot(old)
        if not s:raise ValueError('В старой программе сначала сохраните библиотеку в SQLite.')
        if type(s['expected'])!=int or not 0<=s['expected']<=libstore.MAX_ROWS:raise ValueError('Invalid source snapshot size')
        sid=uuid.uuid4().hex; count=0
        state=json.loads(s['state'])
        if not isinstance(state,dict) or len(s['state'])>4000000:raise ValueError('Invalid snapshot state')
        with new:
            new.execute('BEGIN IMMEDIATE')
            if new.execute('SELECT 1 FROM library_snapshots LIMIT 1').fetchone():raise ValueError('В Standalone уже есть SQLite-копия. Используйте импорт JSON, чтобы не заменять существующие данные.')
            new.execute('INSERT INTO library_snapshots VALUES(?,?,?,0,?)',(sid,time.time(),s['expected'],s['state']))
            for r in old.execute('SELECT pack,id,body FROM library_rows WHERE snapshot=?',(s['id'],)):
                b=json.loads(r['body'])
                if not isinstance(b,dict) or not all(isinstance(b.get(k),str) for k in ('id','ru','en','cat')) or b['id']!=r['id'] or len(b['id'])>200 or len(r['pack'])>200 or len(b['en'])>24000 or len(r['body'])>200000:raise ValueError('Invalid record in old snapshot')
                new.execute('INSERT INTO library_rows VALUES(?,?,?,?)',(sid,r['pack'],r['id'],r['body']))
                count+=1
                if count>s['expected']:raise ValueError('Unexpected row count')
            if count!=s['expected']:raise ValueError('Incomplete source snapshot')
            tables={r[0] for r in old.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'card_ru' in tables:
                new.executemany('INSERT OR IGNORE INTO card_ru VALUES(?,?,?)',old.execute('SELECT id,digest,value FROM card_ru'))
            if 'translations' in tables:
                new.executemany('INSERT OR IGNORE INTO translations VALUES(?,?,?)',old.execute('SELECT key,value,created FROM translations'))
            new.execute('UPDATE library_snapshots SET complete=1 WHERE id=?',(sid,))
        return {'count':count,'id':sid,'ok':True}
