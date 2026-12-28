"""Validate the signed deployment projection without loading any old actor record."""
from swg_test_studio import pull, pull_realm as realm
from swg_test_studio.pull_board import fingerprint, hex_digest, require, verify
from swg_test_studio.store import read_json

MAINTENANCE="Controller-iter13-maintenance"
PREVIOUS="1ee452346e90069e9558ec9e3ca99ef43bd491f569b0610974ff5b0aacb80749"
ERR="C766COMMON requires the accepted forward measurement on this instance"


def accepted(root,state):
    r=state["realm"]
    require(MAINTENANCE in state["jobs"] and r["generation"]!=PREVIOUS,ERR)
    from fresh_build import SEALED, BINDINGS, STATIC_SHA
    m=state["jobs"][MAINTENANCE]
    p=m["plan"]
    review=m["review766"]
    carry=m["carry766"]
    require(m["id"]==MAINTENANCE and m["status"] in pull.COLLECTED and m["tester"]=="W2"
            and m["report"]["outcome"]=="pass" and m["report_sha256"]==fingerprint(m["report"])
            and m["attempt"]==review["attempt"]==carry["attempt"]
            and review["inverse"] is False and review["old_processes_ended"] is True
            and review["prior_generation"]==p["generation"]==PREVIOUS
            and review["generation"]==r["generation"] and state["epoch"]==m["epoch"]+1
            and p["kind"]=="maintenance" and p["target"]==m["baseline"]==realm.baseline(r)
            and carry["scope"]==fingerprint(p) and carry["retained"]["epoch"]==m["epoch"]
            and review["retained"]==fingerprint(carry["retained"]),ERR)
    auth=verify(root,p["approval"],{"approvals"})
    approval=read_json(root/auth["path"])
    require(carry["approval"]==fingerprint(approval) and approval["id"]==m["id"]
            and approval["files"]["manifest.json"]["sha256"]==SEALED
            and approval["files"]["bindings.json"]["sha256"]==BINDINGS,ERR)
    ref=m["report"]["evidence"]
    proof=realm.proof(root,state,m,ref,review=True)
    require(all(proof[k]==r[k] for k in (*realm.BASE,"generation","instance")),ERR)
    doc=read_json(root/ref["path"])
    capture=doc["qa194"]
    pin=verify(root,capture["manifest"],{"approvals","evidence"})
    meta=read_json(root/pin["path"])
    static={k:v for k,v in meta.items() if k!="generation"}
    require(len(meta)==22 and fingerprint(static)==STATIC_SHA
            and all(meta[k]==r[k] for k in ("build","setup","generation"))
            and capture["player_utility"]==meta["player_utility"]
            and doc["common766"]["bindings"]==BINDINGS and doc["common766"]["manifest"]==SEALED,ERR)
    marker=fingerprint(capture)
    projection=dict(maintenance=m["id"],instance=r["instance"],generation=r["generation"],
              predecessor=PREVIOUS,epoch=state["epoch"],inverse=False,measurement=fingerprint(meta),
              marker=marker,installed=meta["player_utility"],jedi501=meta["jedi501"],
              combat_base=meta["combat_base"],auto766=meta["auto766"],manifest=SEALED,bindings=BINDINGS,
              approval=carry["approval"],release_verified=False)
    require(review["review"]==fingerprint(projection),ERR)
    return dict(marker=marker,member=hex_digest(meta["auto766"]),player=hex_digest(meta["player_utility"]))
