"""Local persistent studio data, independent of application files."""
import os, sqlite3, json, time, hashlib, uuid
from pathlib import Path
DATA=Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.local'/'share')/'PromptDockCinema12'/'Data'

def db():
    DATA.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DATA/'studio.sqlite3',timeout=10)
    c.row_factory=sqlite3.Row
    c.execute('PRAGMA journal_mode=WAL')
    c.execute('CREATE TABLE IF NOT EXISTS translations (key TEXT PRIMARY KEY, value TEXT NOT NULL, created REAL NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, state TEXT NOT NULL, payload TEXT NOT NULL, created REAL NOT NULL, result TEXT NOT NULL DEFAULT \'{}\')')
    return c

def key(p):return hashlib.sha256(json.dumps(p,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
def translation(p):
    with db() as c:r=c.execute('SELECT value FROM translations WHERE key=?',(key(p),)).fetchone();return r[0] if r else None

def remember(p,text):
    with db() as c:c.execute('INSERT OR REPLACE INTO translations VALUES (?,?,?)',(key(p),text,time.time()))

def add(p,state='queued'):
    i=uuid.uuid4().hex
    with db() as c:c.execute('INSERT INTO jobs VALUES (?,?,?,?,?)',(i,state,json.dumps(p,ensure_ascii=False),time.time(),'{}'))
    return i

def change(i,state,result=None):
    with db() as c:c.execute('UPDATE jobs SET state=?,result=? WHERE id=?',(state,json.dumps(result or {},ensure_ascii=False),i))

def jobs(limit=200):
    with db() as c:rs=c.execute('SELECT * FROM jobs ORDER BY created DESC LIMIT ?',(limit,)).fetchall()
    return [{**dict(r),'payload':json.loads(r['payload']),'result':json.loads(r['result'])} for r in rs]

def next_job():
    with db() as c:
        r=c.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY created LIMIT 1").fetchone()
    return (r['id'],json.loads(r['payload'])) if r else None

def cancel(i):
    with db() as c:return c.execute("UPDATE jobs SET state='cancelled' WHERE id=? AND state='queued'",(i,)).rowcount==1

def recover():
    # Never restart GPU tasks or kill unverified PIDs after bridge restart.
    with db() as c:c.execute("UPDATE jobs SET state='interrupted' WHERE state IN ('starting','running')")
