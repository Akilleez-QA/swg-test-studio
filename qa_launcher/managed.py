"""Start one previously approved local operator. Routing labels are not authentication."""
import json
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from recovery import original, store, identities, FIELD, require, board, ROLES, HERE

def route():
    routes=json.loads((HERE/"routes.json").read_text())
    require(set(routes)==set(ROLES) and len(set(routes.values()))==len(ROLES),"routes")
    role,=[r for r,t in routes.items() if os.environ.get("CODEX_THREAD_ID")==t]
    require(os.environ.get("SWG_PULL_ACTOR", role)==role, "mixed role")
    return role


def select(root):
    role=route()
    db,_,inode=original(root)
    require(not os.getenv("SWG_PULL_KEY_FILE") and
            os.getenv("SWG_PULL_BOARD",str(root))==str(root),"existing selection")
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as con:
        state=json.loads(con.execute("SELECT body FROM board WHERE id=1").fetchone()[0])
    link=next(x for x in reversed(state[FIELD]) if role in x["roles"])
    require(link["uid"]==os.getuid() and state["inode"]==inode==link["inode"] and
            state["root"]==str(root)==link["root"] and link["routes"]==board.sha((HERE/"routes.json").read_bytes()),
            "different recovery")
    key=store(root,role,link["revision"])
    require(link["current"][role]==identities(state)[role]==board.key_hash(root,key),"retired selection")
    return role,key


def main():
    try:
        root=Path(sys.argv[1])
        role,key=select(root)
        args=sys.argv[2:]
        os.environ.update(SWG_PULL_BOARD=str(root),SWG_PULL_ACTOR=role,SWG_PULL_KEY_FILE=str(key))
        if args==["check"]:
            print(role,"current selection verified. No operation started.")
            return
        if args in (["ready"],["launch"]) and role in ("W1","W3","W8"):
            from qa_launcher.current import prepare
            prepare((root,role,key))
            if args==["ready"]:
                return
            import launch
            sys.argv=[sys.argv[0],role,"--board",str(root)]
            return launch.main()
        if args and args[0]=="pull" and role in ("W1","W2"):
            require(len(args)>1 and args[1] in {"show","idle","ready","advance","assign","claim","start",
                "inspect-service","refresh","submit","collect","finish","accept","progress","checkpoint"},
                "unsupported command")
            require(not any(x.startswith(("--board","--key","--actor")) for x in args),"fixed context")
            from swg_test_studio import cli
            return cli.main(args)
        if len(args)==2 and args[0]=="result" and role=="W1":
            import beta264, fresh_queue, intake1176
            require(args[1] in intake1176.CASES,"registered case")
            row=beta264.snapshot(root,role,key)["fresh766"][args[1]]
            print(json.dumps(fresh_queue.public(row),allow_nan=False))
            return
        if args and args[0]=="collect" and role=="W1":
            import fresh
            sys.argv=["fresh.py",*args]
            print(json.dumps(fresh.main()))
            return
        raise ValueError("command")
    except (Exception,KeyboardInterrupt) as e:
        raise SystemExit("Managed startup stopped. Preserve the board. "+type(e).__name__) from None

if __name__=="__main__":
    raise SystemExit(main())
