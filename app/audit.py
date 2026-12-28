from pathlib import Path
import sqlite3,os,json
from datetime import datetime,timezone

def connection():
    p=Path(os.getenv("SENTINEL_DB","data/audit.sqlite3"))
    p.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(p);c.row_factory=sqlite3.Row
    c.execute("CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY,plan_id TEXT UNIQUE NOT NULL,created_at TEXT NOT NULL,decision TEXT NOT NULL,note TEXT NOT NULL,payload TEXT NOT NULL)")
    return c

def decide(plan_id,decision,note,payload):
    with connection() as c:
        try:
            c.execute("INSERT INTO audit(plan_id,created_at,decision,note,payload) VALUES(?,?,?,?,?)",(plan_id,datetime.now(timezone.utc).isoformat(),decision,note,json.dumps(payload)))
        except sqlite3.IntegrityError as exc:raise ValueError("This exact scenario has already been reviewed.") from exc
    return {"plan_id":plan_id,"decision":decision}

def entries():
    with connection() as c:
        return [{**dict(r),"payload":json.loads(r["payload"])} for r in c.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 100")]
