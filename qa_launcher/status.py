"""Read-only local outcome of a single owner operation. No workflow file access."""
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from recovery import original,require,pin,FIELD
from managed import route


def status(root,tag):
    require(route()=="W1" and re.fullmatch("[a-f0-9]{16}",tag),"coordinator only")
    db,_,ino=original(root)
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as con:
        con.execute("PRAGMA query_only=ON")
        con.execute("BEGIN")
        state=json.loads(con.execute("SELECT body FROM board WHERE id=1").fetchone()[0])
        require(state["root"]==str(root) and state["inode"]==ino and original(root)[2]==ino,"original")
        links=state.get(FIELD,[])
        audit={json.loads(data).get("link") for data, in con.execute(
            "SELECT data FROM audit WHERE actor='W1' AND action='mac-owner-recovery'")}
        matched=[l for l in links if l["before"].startswith(tag) and pin(l) in audit]
        gamma=state["jobs"].get("W3-185-redeed",{})
        sql=con.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name='studio_185_park365'").fetchone()
        guarded=bool(sql and "Retain disconnected SWG-185 checkpoint" in sql[0] and
                     "$.members.W2" in sql[0] and gamma.get("status")=="parked" and
                     isinstance(gamma.get("pause365"),dict))
        same=pin(state).startswith(tag)
        return {"outcome":"committed" if len(matched)==1 else
                "not-committed" if same and not matched and not links and not audit else "unknown",
                "unchanged_from_preview":same,"protected_W2":guarded}


if __name__=="__main__":
    try:print(json.dumps(status(Path(sys.argv[1]),sys.argv[2])))
    except Exception:sys.exit("Read-only outcome unavailable")
