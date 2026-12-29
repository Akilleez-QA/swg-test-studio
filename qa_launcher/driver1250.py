"""Start the exact measured M27 parity engine with the current board reader."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
HOST=HERE.parent
ENGINE="e9028fec515234133e30521e819538b77905b5d7f4794f7e24d77105e5bd49b5"
DEPLOYED="f819225855031e4a373930a776e2005c5fb67ce995cea8bd8121eb9dbb9ae74d"
CASES={"W3":("Controller-P13-367",14,"fa31c02811"),"W8":("Controller-P13-219",17,"433e9896d4")}


def check(ok):
    if not ok: raise ValueError("unmatched M27")


def inventory(folder):
    check(folder.resolve(strict=True)==folder)
    files={}
    for path in folder.iterdir():
        if path.suffix in (".py",".swift",".mjs") or path.name=="parity_modules.json":
            check(path.resolve(strict=True)==path and path.is_file())
            files[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def digest(files):
    return hashlib.sha256(json.dumps({k:v for k,v in files.items() if not k.endswith(".json")},sort_keys=True).encode()).hexdigest()


def engine():
    """Import only parity from the canonical unmodified driver distribution."""
    source=HOST.parent/"common1198-studio"/"swg_test_studio"
    previous=inventory(source)
    local=inventory(HOST/"swg_test_studio")
    check(digest(previous)==ENGINE and digest(local)==DEPLOYED)
    check({k for k in set(local)|set(previous) if local.get(k)!=previous.get(k)}
          =={"authority.py","pull_board.py"})
    sys.path[:0]=[str(HOST),str(HERE)]
    import swg_test_studio
    name="swg_test_studio.parity"
    check(name not in sys.modules)
    spec=importlib.util.spec_from_file_location(name,source/"parity.py")
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    swg_test_studio.parity=module
    check(module.WORKER.parent==source and previous==inventory(source))
    return module,local


def match(state,who,module,local):
    from fresh_peer import _grant
    from swg_test_studio import pull_realm as service
    from swg_test_studio.pull_board import fingerprint
    import archive1210 as a
    case,version,prefix=CASES[who]
    row=state["fresh766"][case]
    review=state["jobs"]["Controller-iter27-maintenance"]["review1198"]
    realm=state["realm"]
    check(row["tester"]==who and row["version"]==version and row["attempt"].startswith(prefix)
          and row["stage"]=="offered" and row["status"]=="assigned" and row["started"] is None
          and row["action"] is row["world"] is row["driver_active"] is False
          and not row["events"] and "birth" not in row and row["attempt"] not in state["fresh_actors"]
          and realm["generation"]==row["generation"]==a.GEN==review["generation"]
          and review["inverse"] is False and review["old_processes_ended"] is True)
    grant=_grant(state,row)
    old=module.digest([{},realm["build"],module.HASHES,{k:v for k,v in local.items() if not k.endswith(".json")}])
    conflict=fingerprint([state["root"],state["inode"],state["epoch"],service.baseline(realm),a.GEN,old])
    check(grant["group"]==review["group"]!=conflict)
    return case


def main():
    stage="engine"
    try:
        module,local=engine()
        import managed, beta264, launch, phase1210
        from qa_launcher.current import prepare
        root=Path(sys.argv[1])
        stage="managed selection"
        who,key=managed.select(root)
        check((who=="W1" and sys.argv[2:]==["match"]) or (who in CASES and sys.argv[2:]==["launch"]))
        ctx=root,who,key
        stage="current health"
        prepare(ctx)
        state=beta264.snapshot(*ctx)
        for actor in CASES if who=="W1" else (who,):
            stage=actor+" measured driver"
            case=match(state,actor,module,local)
            stage=actor+" unentered assignment"
            if who=="W1":
                import time
                phase1210.project(root,state)
                check(state["now"]<=int(time.time()))
                phase1210.q._check(root,dict(state,now=int(time.time())),state["fresh766"][case])
            else:
                check(launch.pending(phase1210,ctx,case,state)==state["fresh766"][case]["attempt"])
            print(actor,"original offer intact. Prior engine differs. Measured M27 driver matches.",flush=True)
        if who=="W1":return
        stage="foreground"
        os.environ.update(SWG_PULL_ACTOR=who,SWG_PULL_BOARD=str(root),SWG_PULL_KEY_FILE=str(key))
        sys.argv=[sys.argv[0],who,"--board",str(root)]
        return launch.main()
    except Exception:
        raise SystemExit("Stopped at "+stage+". Preserve offers.") from None

if __name__=="__main__":main()
