"""Validate the signed deployment projection without loading any old actor record."""
from swg_test_studio import pull, pull_realm as realm
from swg_test_studio.pull_board import fingerprint, hex_digest, require, verify
from swg_test_studio.store import read_json

MAINTENANCE="Controller-iter14-maintenance"
PREVIOUS="d7e0ddb4d05ccccbee39fbe7510f06b8d7a2595c436096467cea0827b50e0a8b"
ERR="C810COMMON requires the accepted forward measurement on this instance"


def accepted(root,state):
    r=state["realm"]
    require(MAINTENANCE in state["jobs"] and not state.get("fault")
            and r["instance"]==state["instance"] and r["generation"]!=PREVIOUS,ERR)
    from fresh_build import SEALED, BINDINGS, STATIC_SHA
    m=state["jobs"][MAINTENANCE]
    p=m["plan"]
    require("review810" in m and "carry810" in m,ERR)
    review=m["review810"]
    carry=m["carry810"]
    require(m["id"]==MAINTENANCE and m["status"] in pull.COLLECTED and m["tester"]=="W2"
            and m["report"]["outcome"]=="pass" and m["report_sha256"]==fingerprint(m["report"])
            and m["attempt"]==review["attempt"]==carry["attempt"]
            and review["inverse"] is False and review["old_processes_ended"] is True
            and review["release_verified"] is False
            and review["source"]==carry["prior"]==carry["retained"]["source"]
            and review["prior_group"]==carry["group"]!=review["group"]
            and review["prior_generation"]==p["generation"]==PREVIOUS
            and review["generation"]==r["generation"] and state["epoch"]==m["epoch"]+1
            and p["designated"]=="W2" and p["kind"]=="maintenance" and p["target"]==m["baseline"]==realm.baseline(r)
            and carry["scope"]==fingerprint(p) and carry["retained"]["epoch"]==m["epoch"]
            and review["retained"]==fingerprint(carry["retained"]),ERR)
    auth=verify(root,p["approval"],{"approvals"})
    approval=read_json(root/auth["path"])
    require(carry["approval"]==fingerprint(approval) and approval["id"]==m["id"]
            and approval["operator"]=="W2" and approval["target"]==p["target"]
            and approval["files"]["manifest.json"]["sha256"]==SEALED
            and approval["files"]["bindings.json"]["sha256"]==BINDINGS,ERR)
    ref=m["report"]["evidence"]
    proof=realm.proof(root,state,m,ref,review=True)
    require(all(proof[k]==r[k] for k in (*realm.BASE,"generation","instance")),ERR)
    doc=read_json(root/ref["path"])
    stop=doc.get("c810",{})
    require(set(stop)=={"predecessor","normal_stop","old_processes_ended","stopped","failed_generation"}
            and stop["predecessor"]==PREVIOUS and stop["normal_stop"] is True
            and stop["old_processes_ended"] is True and stop["failed_generation"] is None
            and type(stop["stopped"]) is int and m["service_check"]["observed"]<=stop["stopped"]<=doc["observed"],ERR)
    capture=doc["qa194"]
    require(set(capture)=={"manifest","player_utility"},ERR)
    pin=verify(root,capture["manifest"],{"approvals","evidence"})
    meta=read_json(root/pin["path"])
    static={k:v for k,v in meta.items() if k!="generation"}
    require(len(meta)==22 and fingerprint(static)==STATIC_SHA
            and all(meta[k]==r[k] for k in ("build","setup","generation"))
            and capture["player_utility"]==meta["player_utility"]
            and "common810" in doc and doc["common810"]["bindings"]==BINDINGS
            and doc["common810"]["manifest"]==SEALED,ERR)
    marker=fingerprint(capture)
    projection=dict(maintenance=m["id"],instance=r["instance"],generation=r["generation"],
              predecessor=PREVIOUS,epoch=state["epoch"],inverse=False,measurement=fingerprint(meta),
              marker=marker,installed=meta["player_utility"],jedi501=meta["jedi501"],
              combat_base=meta["combat_base"],auto766=meta["auto766"],manifest=SEALED,bindings=BINDINGS,
              approval=carry["approval"],release_verified=False)
    require(review["review"]==fingerprint(projection),ERR)
    return dict(marker=marker,member=hex_digest(meta["auto766"]),player=hex_digest(meta["player_utility"]))
