"""One authenticated sub-operation on a ticket. No stored character is reused.

The normal board transaction owns the attempt, allocation, history, collection
and tester identity. A previous held job remains independently protected.
"""
from copy import deepcopy
import secrets

from swg_test_studio import pull, pull_realm as realm
from swg_test_studio.pull_board import (audit, fingerprint, pinned,
                                       require, transaction, verify)
from swg_test_studio.store import read_json, write_json
from fresh_requirements import requirements
import fresh_capacity
from qa_launcher.pool1468 import reservation1690

# Original handoffs are inputs, never a source of actor authority.
SOURCES = {"Controller-P03-727":(10,"collected"), "Controller-P01-77":(15,"collected"),
           "Controller-P02-89":(62,"quarantined"), "W3-1002-scout":(134,"parked")}


def public(j):
    return {k:j[k] for k in ("id","status","version","tester","recipe","attempt","bindings",
                             "deadline","request_sha","generation","stage","expected","outcome","issue","report","exit","action")
            if k in j}


def parent(root,state,case):
    j=state["jobs"][case]
    require(j["id"]==case and (j["version"],j["status"])==SOURCES[case],"changed original case")
    if j["status"]=="collected":
        require(not j.get("driver_active") and j["report_sha256"]==fingerprint(j["report"])
                and j["report"]["outcome"]=="partial","prior work not partial")
        verify(root,j["report"]["evidence"],{"evidence"})
    elif j["status"]=="parked":
        h=j["retired766"]
        require(j["tester"] is None and j["bindings"]=={"actor":"eta"}
                and h["prior"]["version"]==133 and h["checkpoint"]==fingerprint(h["prior"])
                and h["actor_released"] is False and not j["driver_active"],"unparked eta")
    else:
        d=j["tester_detached"]
        require(j["driver_active"] is True and j["bindings"]=={"actor":"beta"}
                and d["disposition"]=="tester-only" and d["source"]==61
                and d["category"]=="before-seal","beta custody changed")
    verify(root,j["source"],{"inbox","assignments","returns"})
    return j


def requested(root,state,j):
    if "phase825" in j:
        import phase825
        return phase825.validate(root,state,j)
    old=parent(root,state,j["id"])
    ref=verify(root,j["input"],{"assignments","procedures"})
    spec=requirements(j["id"],read_json(root/ref["path"]))
    require(j["parent"]==fingerprint(old) and j["spec"]==spec and j["tester"]==spec["tester"]
            and j["request_sha"]==fingerprint([spec,ref,j["parent"]])
            and j["requester"]==old["requester"] and j["source"]==old["source"],"request changed")
    return spec


def request(ctx,case,version,path):
    root,who,key=ctx
    require(who=="W1" and case in SOURCES,"W1 on an existing ticket only")
    with transaction(*ctx) as (con,state):
        old=parent(root,state,case)
        require(type(version) is int and version==old["version"],"stale original version")
        ref=pinned(root,path,{"assignments","procedures"})
        spec=requirements(case,read_json(root/ref["path"]))
        tester=spec["tester"]
        require(tester!=old["requester"] and "protocol" in pull.member_ok(root,state,tester)["capabilities"],"protocol role required")
        source=fingerprint(old)
        pin=fingerprint([spec,ref,source])
        records=state.setdefault("fresh766",{})
        if case in records:
            current=records[case]
            require(current["request_sha"]==pin,"existing request differs")
            requested(root,state,current)
            return public(current)
        j=dict(id=case,requester=old["requester"],source=old["source"],parent=source,
               status="queued",version=1,input=ref,request_sha=pin,spec=spec,tester=tester,
               recipe=spec["recipe"],history=[],stage="awaiting-assignment")
        records[case]=j
        out=public(j)
        audit(con,who,"fresh-request",case,out)
        return out


def status(ctx,case=None):
    root,who,key=ctx
    with transaction(*ctx) as (_,state):
        rows=state.get("fresh766",{})
        return [public(j) for k,j in rows.items() if (case is None or k==case)
                and (who=="W1" or j["tester"]==who)]


SLOTS=fresh_capacity.SLOTS
BUSY={"assigned","running","quarantined"}


def _protect(con):
    # Older versions cannot see the extra active phases. Preserve their read
    # access, but reject any competing tester, lifecycle change or live lock.
    con.execute("""
    CREATE TRIGGER IF NOT EXISTS fresh_766_protection BEFORE UPDATE OF body ON board
      WHEN EXISTS (
        SELECT 1 FROM json_each(NEW.body,'$.fresh766') f
        JOIN json_each(NEW.body,'$.jobs') j
        WHERE json_extract(f.value,'$.status') IN ('assigned','running','quarantined')
          AND (
            json_extract(NEW.body,'$.epoch') IS NOT json_extract(OLD.body,'$.epoch')
            OR json_extract(NEW.body,'$.realm.generation') IS NOT json_extract(OLD.body,'$.realm.generation')
            OR (j.key=f.key AND j.value IS NOT json_extract(OLD.body,'$.jobs.'||j.key))
            OR (json_extract(j.value,'$.status') IN ('running','assigned','claimed','quarantined','recovering','reconciled')
                AND (
                  (json_extract(f.value,'$.tester')=json_extract(j.value,'$.tester')
                   AND json_type(j.value,'$.tester_detached') IS NOT 'object'
                   AND json_type(f.value,'$.tester_detached') IS NOT 'object')
                  OR json_type(j.value,'$.pending')='object'
                  OR (json_extract(j.value,'$.plan.kind')='maintenance'
                      AND json_type(j.value,'$.service_check')='object')
                  OR EXISTS (SELECT 1 FROM json_each(j.value,'$.locks') a
                             JOIN json_each(f.value,'$.locks') b ON a.value=b.value)))))
    BEGIN SELECT RAISE(ABORT,'Fresh tester, assignment or service conflict'); END
    """)


def _deployment(root,state):
    # Startup and maintenance are never functions of a fresh tester.
    import service838
    if service838.MAINTENANCE in state["jobs"] and "review838" in state["jobs"][service838.MAINTENANCE]:
        accepted=service838.accepted
    else:
        from fresh_service import accepted
    require(not state.get("paused") and realm.healthy(state),"paused, stale or unavailable shared service")
    require(not any(j.get("pending") or (j.get("world") and not pull.pull_window.shared(j))
                for j in pull.active(state) if j["status"]!="parked" and not pull.offline(j)),
            "incompatible service operation")
    require(not any(h.get("world") for h in state["holds"].values()),"shared service held")
    r=state["realm"]
    realm.validate_setup(r)
    require(r["instance"]==state["instance"] and "tatooine" in r["scenes"],"wrong service")
    verify(root,r["receipt"],{"evidence"})
    return accepted(root,state)


def _held(state, *, testers=False):
    # Installed deployments before C838 keep fresh jobs outside pull.active.
    # Count each actual reservation once in either representation.
    active=pull.occupied(state) if testers else pull.active(state)
    seen={id(row) for row in active}
    return active+[j for j in state.get("fresh766",{}).values()
                   if id(j) not in seen and j["status"] in BUSY
                   and not (testers and j.get("tester_detached"))]


def _resources(state,exclude=None):
    if exclude is not None:
        exclude=reservation1690.current(state,exclude)
    reserved=set()
    count=0
    for j in _held(state)+list(state["holds"].values()):
        if j is exclude:
            continue
        locks=set(j.get("locks",[]))
        reserved.update(locks)
        if j.get("status")=="parked" or j.get("tester_detached") and not j.get("peer_uncertain"):
            continue
        count+=max(len(j.get("bindings",{})),sum(x.startswith("slot:") for x in locks))
    return count,reserved


def _available(root,state,j):
    return reservation1690.available(root,state,j,member=pull.member_ok,held=_held,
                                     resources=_resources,fingerprint=fingerprint)


def _code(recipe):
    # Deterministic operator revision. Do not retry on a changed timestamp.
    from pathlib import Path
    from swg_test_studio.pull_board import sha
    here=Path(__file__).resolve().parent
    common = """fresh_capacity.py fresh_create.py fresh_create.mjs fresh_queue.py service838.py build838.py fresh_exchange.py fresh_service.py fresh_build.py fresh_dialog.py
        fresh_requirements.py fresh_input.py fresh_input.mjs fresh_operator.py fresh_peer.py fresh_volume.py
        enter616.py equipment484.mjs login423.mjs""".split()
    ordinary="""ordinary_worker727.mjs quest_world541.mjs medic725.mjs expertise756.mjs palace_peer723.mjs
                journal464.mjs medic_measure725.mjs comm_client289.mjs palace457.mjs quest_build541.mjs"""
    extra={"medic727":ordinary+" fresh_medic.py medic725.py medic_measure725.mjs",
           "palace77":ordinary+" fresh_palace.py palace_peer723.mjs palace457.json palace457.mjs journal464.mjs",
           "scout1002":"fresh_scout.py fresh_scout.mjs scout_worker400.mjs scout_worker715.mjs comm_client289.mjs",
           "jedi89":"""fresh_jedi.py fresh_jedi.mjs fresh_site.py jedi_window501.py jedi_hits442.py jedi_run442.py
                  jedi_feed501.py jedi442.mjs jedi_worker442.mjs jedi_deferred501.mjs jedi_arrival707.mjs"""}
    if recipe in ("burst400","cache68imperial","cache68rebel"):
        both = """phase825.py birth825.py intake825.py cache825.py burst825.py exchange838.py
            controller838.py control_cache838.py host838.py steps825.py legs838.py burst_chain838.py runtime838.mjs solo838.mjs
            operator838.mjs owners838.mjs pair838.mjs fire825.mjs measure825.mjs approach838.mjs
            run_cache838.mjs cache_client838.mjs cache825.mjs cache_route825.mjs draci829.mjs transport825.mjs
            comm_client289.mjs quest_world541.mjs journal464.mjs action825.mjs swg_test_studio/trade_wire.mjs """
        extra[recipe] = both
    files={f:sha((here/f).read_bytes()) for f in common+extra[recipe].split()}
    files["reservation1690.py"]=sha(Path(reservation1690.__file__).read_bytes())
    return fingerprint(files)


def _authorize(state,j):
    return fingerprint([state["instance"],state["inode"],j["epoch"],j["id"],j["parent"],
              j["request_sha"],j["tester"],j["member"],j["attempt"],j["bindings"],
              j["plan"],j["deployment"],j["revision"],j["serial"]])


def _check(root,state,j):
    j=reservation1690.current(state,j)
    requested(root,state,j)
    role,busy=_available(root,state,j)
    require(j["epoch"]==state["epoch"] and j["member"]==role
            and j["generation"]==state["realm"]["generation"] and j["baseline"]==realm.baseline(state["realm"])
            and j["deployment"]==_deployment(root,state) and j["revision"]==_code(j["recipe"])
            and j["authorization_sha"]==_authorize(state,j) and j["deadline"]>state["now"]>=j["issued"]
            and j["plan"]["expires"]>state["now"] and j["world"] is False,"stale assignment, code or deployment")
    require(not busy.intersection(j["locks"]) and j["id"] not in state["holds"]
            and all("slot:"+slot in j["locks"] for slot in j["bindings"].values()),"allocation conflict")
    realm.check_plan(state,j,j["plan"])


def assign(ctx,case,expected):
    root,who,key=ctx
    require(who=="W1","W1 assigns the tester")
    with transaction(*ctx) as (con,state):
        if case in state.get("fresh825",{}):
            import phase825
            j,expected=phase825.materialize(root,state,case,expected)
        else:
            j=state["fresh766"][case]
        spec=requested(root,state,j)
        prior=j.get("attempt")
        if j["status"] in BUSY and expected in (str(j["version"]),j["request_sha"]):
            if j["status"]=="assigned" and j["deadline"]<=state["now"]:
                # No entry was accepted. A new assignment can never use its nonce.
                j["history"].append(dict(attempt=prior,disposition="expired-unclaimed"))
                j.update(status="queued")
            else:
                return public(j)
        require(expected==j["request_sha"] and j["status"] in ("queued","correctable"),"changed or spent request")
        dep=_deployment(root,state)
        if "phase825" in j:
            phase825.supported(dep,spec)
        fresh_capacity.ledger(state)
        code=_code(spec["recipe"])
        if j["status"]=="correctable":
            failure=j["history"][-1]
            require(failure["outcome"]=="partial" and not failure["action"]
                    and (dep["member"],code)!=(failure["member"],failure["revision"]),
                    "setup unchanged or action already reserved")
        member,busy=_available(root,state,j)
        count,_=_resources(state,j)
        bindings=fresh_capacity.reserve(spec,10-count,busy.union(state["setup"]["slots"]),
                                        interaction=j.get("interaction"))
        resources={"jedi89":["jedi664-site"],"palace77":["palace-portal-0"]}.get(spec["recipe"],[])
        if "phase825" in j:
            resources=["burst400-site" if j["interaction"] else "cache68-draci"]
            require(not busy.intersection("resource:"+x for x in resources),"site busy")
        now=state["now"]
        r=state["realm"]
        attempt=secrets.token_hex(16)
        require(attempt!=prior and attempt not in state.get("fresh_actors",{})
                and not any(attempt==q.get("attempt") for q in state["fresh766"].values()),
                "operation collision")
        plan=dict(kind="protocol",designated=j["tester"],roles={k:[s] for k,s in bindings.items()},surface=None,
                  resources=resources,requires=[],depends=[],node=None,world=False,scenes=[spec["scene"]],
                  setup=r["setup"],generation=r["generation"],expires=now+3600,procedure=j["input"])
        pull.change(j,"assigned",stage="offered",issued=now,deadline=now+pull.TTL,serial=len(j["history"])+1,
                    member=member,attempt=attempt,epoch=state["epoch"],plan=plan,baseline=realm.baseline(r),realm=r,
                    generation=r["generation"],deployment=dep,revision=code,world=False,
                    bindings=bindings,locks=sorted(["slot:"+s for s in bindings.values()]+["resource:"+x for x in resources]),
                    driver_active=False,started=None,events=[],action=False)
        j["authorization_sha"]=_authorize(state,j)
        _check(root,state,j)
        _protect(con)
        audit(con,who,"fresh-assign",case,public(j))
        return public(j)


def _current(ctx,state,case,attempt):
    root,who,_=ctx
    j=state["fresh766"][case]
    require(j["tester"]==who!="W1" and j["attempt"]==attempt and j["status"]=="running","wrong tester or attempt")
    _check(root,state,j)
    return j


def begin(ctx,case,attempt):
    with transaction(*ctx) as (con,state):
        j=state["fresh766"][case]
        require(j["status"]=="assigned" and j["tester"]==ctx[1]!="W1"
                and j["attempt"]==attempt and not j.get("started"),"assignment already taken or wrong tester")
        _check(ctx[0],state,j)
        pull.change(j,"running",started=state["now"],deadline=state["now"]+1800,stage="creating")
        audit(con,ctx[1],"fresh-accept",case,public(j))
        return deepcopy(j)


def check(ctx,case,attempt):
    with transaction(*ctx) as (_,state):
        j=_current(ctx,state,case,attempt)
        return deepcopy(j)


def birth(ctx,case,attempt,receipt,profile):
    from fresh_exchange import _validate
    with transaction(*ctx) as (con,state):
        j=_current(ctx,state,case,attempt)
        require("phase825" not in j and j["stage"]=="creating" and "birth" not in j,"creation already recorded")
        signed=dict(receipt,creation_receipt_sha=fingerprint([j["authorization_sha"],receipt,
                                                          j["member"],j["generation"],j["serial"]]))
        _validate(ticket(ctx,j),profile,signed)
        # Old commitments remain unavailable even after ordinary retirement.
        seen,roster=fresh_capacity.ledger(state)
        commitment=fresh_capacity.bind(j["spec"],j["bindings"],"actor",ctx[1],attempt,signed,seen,roster=roster)
        locks=sorted(j["locks"]+["actor:"+signed["actor"],"account:"+signed["account"]])
        require(not _resources(state,j)[1].intersection(locks),"actor in use")
        state.setdefault("fresh_actors",{})[attempt]=signed
        pull.change(j,"running",stage="created",birth=signed,commitment=commitment,locks=locks)
        audit(con,ctx[1],"fresh-birth",case,dict(attempt=attempt,receipt=signed["creation_receipt_sha"]))
        return deepcopy(j)


def ticket(ctx,j):
    return dict(board=str(ctx[0]),id=j["id"],slot=j["bindings"]["actor"],tester=j["tester"],
                attempt=j["attempt"],generation=j["generation"],build=j["baseline"]["build"],
                setup=j["baseline"]["setup"],expires=j["plan"]["expires"],
                profession=j["spec"]["setup"]["profession"],authorization_sha=j["authorization_sha"],
                recipe=j["recipe"])


CACHE_ACTIONS = ["arrival","cave","return","abandon"]


def record(ctx,case,attempt,step,observation):
    with transaction(*ctx) as (con,state):
        j=_current(ctx,state,case,attempt)
        if "phase825" in j:
            import phase825
            created=phase825.ready(state,j)
        else:
            created=j.get("birth")
        require(j["status"]=="running" and "report" not in j and created and j["driver_active"] and step not in [e["step"] for e in j["events"]],
                "repeated or unowned action")
        gate={"medic727":["arm","cast"],"palace77":["walk"],"scout1002":["equip","confirm"],
              "jedi89":["base","bonus","strike","flurry"],"burst400":["inside","outside"],
              "cache68imperial":CACHE_ACTIONS,"cache68rebel":CACHE_ACTIONS}[j["recipe"]]
        require(gate[len(j["events"]):][:1]==[step],"out of order observation")
        event=dict(step=step,at=state["now"],digest=fingerprint(observation),attempt=attempt)
        j["events"].append(event)
        j.update(stage=step,action=j["action"] or step not in ("arm","bonus"))
        audit(con,ctx[1],"fresh-action",case,event)
        return fingerprint(event)



def supervisor(ctx,case,attempt,owner):
    with transaction(*ctx) as (con,state):
        j=_current(ctx,state,case,attempt)
        require(j["stage"]=="created" and not j["driver_active"]
                and owner["pool"]==list(j["bindings"].values()),"supervisor already admitted")
        if "phase825" in j:
            import phase825
            phase825.ready(state,j)
        else:
            require(j["birth"]==state["fresh_actors"][attempt],"changed birth")
            fresh_capacity.ready(j["spec"],j["bindings"],attempt,{"actor":j["birth"]},{"actor":j["commitment"]})
        pull.change(j,"running",stage="preparing",driver_active=True,driver_owner=owner)
        audit(con,ctx[1],"fresh-supervisor",case,dict(attempt=attempt,operation=owner["operation"]))


def observed(ctx,case,attempt,result):
    """Return proof independently of later disposal. Never attest an unseen exit."""
    root,who,key=ctx
    with transaction(*ctx) as (con,state):
        j=state["fresh766"][case]
        require(j["tester"]==who and j["status"]=="running" and j["attempt"]==attempt
                and "report" not in j,"not the original tester or already filed")
        row=dict(id=case,attempt=attempt,tester=who,recipe=j["recipe"],generation=j["generation"],
                 authorization=j["authorization_sha"],observed=state["now"],events=j["events"],
                 creation=j.get("birth",{}).get("creation_receipt_sha"),result=result)
        if "phase825" in j:
            row["creations"]={role:b["creation_receipt_sha"] for role,b in j.get("births",{}).items()}
        relative=f"evidence/{attempt}/fresh.json"
        target=root/relative
        require(target.resolve()==target,"unsafe evidence path")
        write_json(target,row)
        ref=pinned(root,relative,{"evidence"})
        require(read_json(target)==row,"changed evidence")
        j.update(stage="observed",report=ref,expected=fingerprint(row),issue=result.get("issue"))
        audit(con,who,"fresh-observation",case,dict(attempt=attempt,expected=j["expected"],evidence=ref))
        return public(j)


def retired(ctx,case,attempt,exit_state,owner=None):
    from swg_test_studio import driver_claim,parity
    with transaction(*ctx) as (con,state):
        j=state["fresh766"][case]
        require(j["tester"]==ctx[1] and j["attempt"]==attempt and j["status"]=="running"
                and j["stage"]=="observed" and j.get("driver_owner")==owner,"wrong operation end")
        exits=exit_state if "phase825" in j else {"actor":exit_state}
        j["disposition"]=fresh_capacity.disposition(j["bindings"],exits)
        ended=not j["disposition"]["quarantined"]
        if owner and ended:
            driver_claim.leave(parity.LEASE,owner,attempt)
        j["exit"]=exit_state
        if not ended:
            j.update(peer_uncertain=True,tester_detached=dict(source="fresh766",manager="W1",actor_unresolved=True))
        pull.change(j,"submitted" if ended else "quarantined",stage="retired" if ended else "isolated",
                    driver_active=bool(owner and not ended))
        audit(con,ctx[1],"fresh-disposition",case,dict(attempt=attempt,**exit_state))
        return public(j)


def collect(ctx,case,expected,outcome,summary):
    root,who,key=ctx
    require(who=="W1" and outcome in ("pass","fail","partial"),"W1 collects the focused observation")
    with transaction(*ctx) as (con,state):
        j=state["fresh766"][case]
        require(j["stage"] in ("observed","retired","isolated") and j["expected"]==expected,
                "stale or missing observation")
        ref=verify(root,j["report"],{"evidence"})
        row=read_json(root/ref["path"])
        require(fingerprint(row)==expected and row["attempt"]==j["attempt"],"changed evidence")
        if outcome!="partial":
            require(j["action"] and row["result"].get("measured") is True,"no gameplay evidence")
        review=dict(outcome=outcome,summary=pull.message(summary),expected=expected,reviewer="W1")
        require("review" not in j or review==j["review"],"changed result")
        j.update(outcome=outcome,review=review)
        path=root/"returns"/f'{j["requester"]}-{case}-{j["attempt"]}.json'
        receipt=dict(id=case,requester=j["requester"],revision=j["source"],report=ref,
                     review=review,tickets=j["spec"]["tickets"])
        require(path.resolve()==path,"unsafe return path")
        if not path.exists():
            write_json(path,receipt)
        require(read_json(path)==receipt,"conflicting return")
        audit(con,who,"fresh-collect",case,receipt)
        return receipt


def corrected(ctx,case,expected):
    """W1 specifies a real correction. A new duty can only run unperformed gameplay."""
    root,who,key=ctx
    require(who=="W1","W1 only")
    with transaction(*ctx) as (con,state):
        j=state["fresh766"][case]
        requested(root,state,j)
        ended=(not j["disposition"]["quarantined"] if "phase825" in j
               else j["exit"]["process_ended"])
        require(j["stage"]=="retired" and j["expected"]==expected and j["outcome"]=="partial"
                and not j["action"] and not j["driver_active"] and ended,
                "preserve outstanding action")
        dep=_deployment(root,state)
        require(_code(j["recipe"])!=j["revision"] or dep["member"]!=j["deployment"]["member"],"setup unchanged")
        current=deepcopy(j)
        history=current.pop("history")
        keep={k:j[k] for k in ("id","requester","source","parent","input","request_sha","spec","tester","recipe")}
        if "phase825" in current:
            keep.update(phase825=current["phase825"],interaction=current["interaction"])
        history.append(dict(prior=current,member=current["deployment"]["member"],
                            revision=current["revision"],outcome="partial",action=False))
        j.clear()
        j.update(keep,history=history,status="correctable",stage="corrected",version=current["version"]+1)
        audit(con,who,"fresh-correction",case,dict(supersedes=expected,previous=current["attempt"]))
        key=j["request_sha"]
    return assign(ctx,case,key)
