"""Transactional local library snapshots. Originals remain in browser storage."""
import json, uuid, time, hashlib, re
from studio90_store import db
MAX_ROWS=200000

def connect():
    c=db()
    c.execute('CREATE TABLE IF NOT EXISTS library_snapshots(id TEXT PRIMARY KEY, created REAL, expected INTEGER, complete INTEGER DEFAULT 0, state TEXT)')
    c.execute('CREATE TABLE IF NOT EXISTS library_rows(snapshot TEXT, pack TEXT, id TEXT, body TEXT, PRIMARY KEY(snapshot,pack,id))')
    c.execute('CREATE TABLE IF NOT EXISTS card_ru(id TEXT PRIMARY KEY, digest TEXT, value TEXT)')
    return c

def call(path,p):
    with connect() as c:
        if path=='/library/start':
            n=p.get('count'); st=p.get('state')
            if type(n)!=int or not 0<=n<=MAX_ROWS or not isinstance(st,dict) or len(json.dumps(st))>4000000:raise ValueError('Invalid snapshot')
            # Keep last complete snapshot intact, discard unfinished ones.
            c.execute('DELETE FROM library_rows WHERE snapshot IN (SELECT id FROM library_snapshots WHERE complete=0)');c.execute('DELETE FROM library_snapshots WHERE complete=0')
            i=uuid.uuid4().hex;c.execute('INSERT INTO library_snapshots VALUES(?,?,?,0,?)',(i,time.time(),n,json.dumps(st,ensure_ascii=False)));return {'id':i}
        if path in ('/library/add','/library/finish'):
            i=p.get('id');s=c.execute('SELECT * FROM library_snapshots WHERE id=? AND complete=0',(i,)).fetchone()
            if not s:raise ValueError('Snapshot expired or complete')
            if path.endswith('/add'):
                rows=p.get('rows');pack=p.get('pack');
                if not isinstance(pack,str) or len(pack)>200 or not isinstance(rows,list) or not 0<len(rows)<=200:raise ValueError('Invalid chunk')
                for r in rows:
                    if not isinstance(r,dict) or not all(isinstance(r.get(k),str) for k in ('id','ru','en','cat')) or len(r['id'])>200 or len(r['en'])>24000 or len(json.dumps(r))>200000:raise ValueError('Invalid row')
                    c.execute('INSERT INTO library_rows VALUES(?,?,?,?)',(i,pack,r['id'],json.dumps(r,ensure_ascii=False)))
            n=c.execute('SELECT count(*) FROM library_rows WHERE snapshot=?',(i,)).fetchone()[0]
            if n>s['expected']:raise ValueError('Too many rows')
            if path.endswith('/finish'):
                if n!=s['expected']:raise ValueError('Incomplete snapshot')
                c.execute('UPDATE library_snapshots SET complete=1 WHERE id=?',(i,))
                # retain two successful generations
                c.execute('DELETE FROM library_rows WHERE snapshot IN (SELECT id FROM library_snapshots WHERE complete=1 ORDER BY created DESC LIMIT -1 OFFSET 2)')
                c.execute('DELETE FROM library_snapshots WHERE complete=1 AND id NOT IN (SELECT id FROM library_snapshots WHERE complete=1 ORDER BY created DESC LIMIT 2)')
            return {'count':n}
        if path in ('/library/status','/library/read'):
            s=c.execute('SELECT * FROM library_snapshots WHERE complete=1 ORDER BY created DESC LIMIT 1').fetchone()
            if not s:return {'count':0,'available':False}
            if path.endswith('/status'):return {'available':True,'count':s['expected'],'created':s['created'],'id':s['id']}
            offset=p.get('offset',0)
            if type(offset)!=int or offset<0 or p.get('id')!=s['id']:raise ValueError('Snapshot changed; restart restore')
            rs=c.execute('SELECT pack,body FROM library_rows WHERE snapshot=? ORDER BY pack,id LIMIT 100 OFFSET ?',(s['id'],offset)).fetchall()
            return {'rows':[[r['pack'],json.loads(r['body'])] for r in rs],'state':json.loads(s['state']) if offset==0 else None}
        if path in ('/library/ru-get','/library/ru-set'):
            if path.endswith('get'):
                pairs=p.get('pairs');
                if not isinstance(pairs,list) or len(pairs)>100:raise ValueError('Invalid translation lookup')
                out={}
                for i,t in pairs:
                    if not isinstance(i,str) or not isinstance(t,str) or len(t)>24000:raise ValueError('Invalid text')
                    r=c.execute('SELECT value FROM card_ru WHERE id=? AND digest=?',(i,hashlib.sha256(t.encode()).hexdigest())).fetchone()
                    if r:out[i]=r[0]
                return {'values':out}
            i,t,v=p.get('id'),p.get('text'),p.get('value')
            if not all(isinstance(x,str) for x in (i,t,v)) or len(i)>200 or len(t)>24000 or not 0<len(v)<=40000:raise ValueError('Invalid translation')
            c.execute('INSERT OR REPLACE INTO card_ru VALUES(?,?,?)',(i,hashlib.sha256(t.encode()).hexdigest(),v));return {'ok':True}
        raise ValueError('Unknown library operation')
