"""Owner-authorized rotation for an existing private Studio board on macOS."""
import argparse
import json
import os
from pathlib import Path
import pwd
import stat
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from swg_test_studio import pull, pull_board as board

ROLES = ("W1", "W2", "W3", "W8")
FIELD = "owner_recovery1233"
require = board.require
pin = board.fingerprint


def private_dir(path, create=False):
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    st = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISDIR(st.st_mode)
            and st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o700, "private directory")


def original(root):
    folder = root / board.DIRECTORY
    db = folder / "queue.sqlite3"
    uid = os.getuid()
    require(uid == os.geteuid() and uid != 0 and root.is_absolute() and root.resolve(strict=True) == root
            and root.stat().st_uid == uid, "local owner")
    private_dir(folder)
    info = db.lstat()
    require(info.st_uid == uid and stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and not (info.st_mode & 0o022), "original board")
    return db, info.st_dev, info.st_ino


def store(root, role, revision, create=False):
    require(role in (*ROLES,"W4","W5","W6","W9","W10","W11") and board.hex_digest(revision), "role")
    own = Path(pwd.getpwuid(os.getuid()).pw_dir).resolve(strict=True)
    directory = own / ".swg-test-studio"
    for name in (None, pin(str(root)), role, revision):
        if name:
            directory /= name
        private_dir(directory, create)
    return directory / "workflow"


def authorize(tag,roles):
    require(sys.platform == "darwin" and os.stat("/dev/console").st_uid == os.getuid()
            and not any(os.getenv(k) for k in ("SSH_TTY","SSH_CONNECTION","SSH_CLIENT")), "local Mac console")
    print("Waiting for macOS device owner authentication for Studio board", tag, flush=True)
    result = subprocess.run(["/usr/bin/swift", str(HERE/"owner.swift"), tag, ",".join(roles)],
                            cwd="/", env={"PATH":"/usr/bin:/bin","HOME":pwd.getpwuid(os.getuid()).pw_dir},
                            stdin=subprocess.DEVNULL, timeout=180, check=False)
    require(result.returncode == 0, "owner authorization denied")


from swg_test_studio.authority import effective as identities


def old_view(state):
    identities(state)
    view=dict(state,format=1)
    view.pop(FIELD,None)
    return view


def eligible(root, state, db_info, roles):
    require(state["root"] == str(root) and state["inode"] == db_info[2] and
            state["format"] in (1,2) and original(root) == db_info, "board identity")
    old_view(state)
    for role in roles[1:]:
        pull.member_ok(root, state, role)
    occupied = pull.occupied(state)
    for key in ("fresh766","fresh825"):
        occupied += [j for j in state.get(key,{}).values() if j["status"] in board.HELD
                     and not (j.get("tester_detached") and not j.get("peer_uncertain"))]
    require(not any(j.get("tester") in roles for j in occupied), "active assignment")
    require(not any(j.get("pending") for j in pull.active(state)), "pending operation")
    require(len(set(identities(state).values())) == len(identities(state)), "role collision")


def recover(root, *, preview=False, expected=None, roles=ROLES):
    require(roles and roles[0]=="W1" and tuple(r for r in ROLES if r in roles)==roles,"role scope")
    info = original(root)
    db = info[0]
    def load(con):
        s=json.loads(con.execute("SELECT body FROM board WHERE id=1").fetchone()[0])
        eligible(root,s,info,roles)
        return s
    with board.closing_database(db) as con:
        state=load(con)
    routes=board.sha((HERE/"routes.json").read_bytes())
    commitment=pin(state)
    if preview:
        return commitment[:16]
    if expected is not None:
        require(expected==commitment[:16],"preview changed")
    authorize(commitment[:16],roles)
    with board.closing_database(db) as con:
        con.execute("BEGIN IMMEDIATE")
        state=load(con)
        require(pin(state)==commitment, "board changed during approval")
        prior={r:identities(state)[r] for r in roles}
        revision=board.secrets.token_hex(32)
        current={}
        for role in roles:
            path=store(root,role,revision,True)
            current[role]=board.make_key(path)["fingerprint"]
            with path.open("rb") as f:
                os.fsync(f.fileno())
            require(current[role]==board.key_hash(root,path),"storage")
        used={m["fingerprint"] for m in state["members"].values()}|set(prior.values())
        require(len(set(current.values()))==len(roles) and not used.intersection(current.values()),"reuse")
        row=dict(roles=list(roles),root=str(root),inode=info[2],revision=revision,prior=prior,current=current,
                 prior_member={r:pin(state["members"][r]) for r in roles[1:]},
                 before=commitment,routes=routes,at=int(time.time()),uid=os.getuid())
        state.setdefault(FIELD,[]).append(row)
        state["format"]=2
        old_view(state)
        board.audit(con,"W1","mac-owner-recovery","",dict(roles=roles,link=pin(row)))
        require(info==original(root),"board changed")
        con.execute("UPDATE board SET body=? WHERE id=1",(json.dumps(state,allow_nan=False),))
        con.commit()


def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--board",type=Path,required=True)
    parser.add_argument("--roles",default=",".join(ROLES))
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preview",action="store_true")
    mode.add_argument("--confirm")
    args=parser.parse_args()
    try:
        routes=json.loads((HERE/"routes.json").read_text())
        require(set(routes)==set(ROLES) and len(set(routes.values()))==4
                and os.getenv("CODEX_THREAD_ID")==routes["W1"],"coordinator only")
        if args.preview:
            print("Eligible. No operation or prompt.",recover(args.board,preview=True,roles=tuple(args.roles.split(","))))
            return
        recover(args.board,expected=args.confirm,roles=tuple(args.roles.split(",")))
    except (Exception,KeyboardInterrupt) as e:
        public={"local owner","private directory","original board","board identity","active assignment",
                "pending operation","local Mac console","owner authorization denied","board changed during approval",
                "coordinator only","preview changed","role collision","storage","reuse","board changed"}
        why=str(e) if str(e) in public else type(e).__name__
        raise SystemExit("Recovery stopped at "+why+". Check status before any further operation.") from None
    print("Owner recovery committed.",args.roles,"retained. No job or service operation.")


if __name__=="__main__":
    main()
