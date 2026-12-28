"""C826SCOUT. Single W1 continuation after the exact retired L822 partial."""
from pathlib import Path
import secrets

import fresh_queue as q
from swg_test_studio.pull_board import fingerprint, require, sha
from swg_test_studio.store import read_json

CASE = "W3-1002-scout"
ATTEMPT_PREFIX = "44bc69c7"
EVIDENCE_PREFIX = "95e9dc97"
REPORT = "29badbf699b818ad3d9cd6f31ee9bd26d151e7601a7c47ad00618032e340c9b4"
PRIOR = "e5d109de27cd3a204a6fc3944017c431467ef97ae7bd82245f2244d9bd8588ac"
WORKER = "2087b5d63a6f07b7e6c60320a87588eabb6e97d2bfed7da132f8f5470b3c63b6"
ADAPTER = "351cbd30697fe7cbd0198bd6c9a90599ce9cd9f66ee5304c426495828818543c"
ERR = "Preserve the spent L822 operation. Exact retired partial and corrected Scout required."


def _adapter():
    here = Path(__file__).resolve().parent
    require(sha((here/"fresh_scout.mjs").read_bytes()) == WORKER
            and sha((here/"fresh_scout.py").read_bytes()) == ADAPTER, ERR)


def _prior(root, state, j):
    spec = q.requested(root, state, j)
    require(j["id"] == CASE and j["version"] == 31 and j["status"] == "submitted"
            and j["stage"] == "retired" and j["expected"] == REPORT and j.get("outcome") == "partial"
            and len(j["attempt"]) == 32 and j["attempt"].startswith(ATTEMPT_PREFIX) and j["revision"] == PRIOR
            and j["tester"] == "W7" and j["recipe"] == spec["recipe"] == "scout1002"
            and j["action"] is True and j["driver_active"] is False and not j.get("peer_uncertain")
            and j["exit"]["ordinary_logout"] is j["exit"]["world_entered"] is j["exit"]["process_ended"] is True
            and j["exit"]["frame"] == "loggedOut" and j["epoch"] == state["epoch"]
            and j["realm"]["instance"] == state["instance"]
            and j["generation"] == j["realm"]["generation"] == state["realm"]["generation"]
            and j["baseline"] == q.realm.baseline(state["realm"])
            and j["authorization_sha"] == q._authorize(state,j), ERR)
    attempt = j["attempt"]
    birth = j["birth"]
    require(state["fresh_actors"][attempt] == birth and birth["attempt"] == attempt
            and birth["status"] == "created" and birth["roster_confirmed"] is True
            and j["bindings"] == {"actor":birth["slot"]} and birth["slot"] in q.SLOTS
            and j["driver_owner"]["pool"] == [birth["slot"]], ERR)
    ref = q.verify(root, j["report"], {"evidence"})
    row = read_json(root/ref["path"])
    # The signed path, file bytes and normalized JSON are independent.
    # verify() checked the entire file SHA. The authorization and the evidence
    # both bind the full attempt, including all digits beyond its public prefix.
    require(ref["sha256"].startswith(EVIDENCE_PREFIX)
            and ref["path"] == f"evidence/{attempt}/fresh.json" and fingerprint(row) == REPORT
            and all(row[k] == j[k] for k in ("id","tester","attempt","recipe","generation","events"))
            and row["authorization"] == j["authorization_sha"] and row["creation"] == birth["creation_receipt_sha"]
            and len(row["events"]) == 1 and row["events"][0]["step"] == "equip"
            and row["events"][0]["attempt"] == attempt, ERR)
    result = row["result"]
    obs = result["observation"]
    require(result["issue"] == obs["issue"] == j["issue"] == "confirm"
            and obs["mode"] == "scout1002" and obs["piece"] == "gloves_camo"
            and obs["pending"] is obs["equip_authorized"] is True
            and obs["confirm_authorized"] is result["measured"] is obs["measured"] is False
            and all(obs[k] is None for k in ("confirmed","regular_slot","wearer_matches","no_trade")), ERR)
    # The retained creation seal and original report independently commit to
    # the same actor on this attempt. No item identity is inferred from a page.
    original=dict(birth)
    seal=original.pop("creation_receipt_sha")
    require(seal == fingerprint([j["authorization_sha"], original, j["member"],
                                 j["generation"], j["serial"]]), ERR)
    review = j["review"]
    receipt = q.pinned(root, f'returns/{j["requester"]}-{CASE}-{attempt}.json', {"returns"})
    require(review["reviewer"] == "W1" and review["outcome"] == "partial" and review["expected"] == REPORT
            and read_json(root/receipt["path"]) == dict(id=CASE, requester=j["requester"],
                revision=j["source"], report=ref, review=review, tickets=spec["tickets"]), ERR)
    return receipt


def scout826(ctx, case, expected):
    """Archive the spent action and offer a separate actor in one signed transaction."""
    root, who, _ = ctx
    require(who == "W1" and case == CASE and expected == REPORT, ERR)
    with q.transaction(*ctx) as (con, state):
        j = state["fresh766"][case]
        receipt = _prior(root, state, j)
        _adapter()
        code = q._code(j["recipe"])
        member, busy = q._available(root, state, j)
        require(member == j["member"] and code != PRIOR
                and q._deployment(root,state) == j["deployment"], ERR)
        slot = next((s for s in q.SLOTS if "slot:"+s not in busy and s not in state["setup"]["slots"]), None)
        require(slot, "No free QA slot")
        attempt = secrets.token_hex(16)
        require(attempt not in state["fresh_actors"]
                and all(x.get("attempt") != attempt for x in state["fresh766"].values())
                and all(x.get("attempt",x.get("prior",{}).get("attempt")) != attempt for x in j["history"]), ERR)
        # Preserve the unmodified consumed authorization, its return and birth.
        # A reusable capacity slot is not an identity. Standard birth checks
        # exclude all previously used actors, profiles and accounts.
        prior = dict(j)
        history = prior.pop("history")
        history.append(dict(prior=prior, member=prior["deployment"]["member"], revision=PRIOR,
                            outcome="partial", action=True, receipt=receipt, scope="C826SCOUT"))
        keep = {k:j[k] for k in ("id","requester","source","parent","input","request_sha","spec","tester",
                                  "recipe","version","member","deployment","generation","epoch","baseline")}
        now, r = state["now"], state["realm"]
        plan = dict(kind="protocol", designated="W7", roles={"actor":[slot]}, surface=None, resources=[],
                    requires=[], depends=[], node=None, world=False, scenes=[j["spec"]["scene"]],
                    setup=r["setup"], generation=r["generation"], expires=now+3600, procedure=j["input"])
        j.clear()
        j.update(keep,history=history)
        q.pull.change(j,"assigned",stage="offered",issued=now,deadline=now+q.pull.TTL,serial=len(history)+1,
                      attempt=attempt,plan=plan,realm=r,revision=code,world=False,bindings={"actor":slot},
                      locks=["slot:"+slot],driver_active=False,started=None,events=[],action=False)
        j["authorization_sha"] = q._authorize(state,j)
        q._check(root,state,j)
        q._protect(con)
        q.audit(con,who,"fresh-scout826",case,dict(previous=prior["attempt"], spent=REPORT,
                prior=fingerprint(prior), receipt=receipt, offer=q.public(j)))
        return q.public(j)
