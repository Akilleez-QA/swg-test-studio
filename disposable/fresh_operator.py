"""Named operator for a fresh disposable. Never accepts a character or profile input."""
from importlib import import_module
from importlib.util import module_from_spec,spec_from_file_location
import hashlib
import os
from pathlib import Path
import secrets
import time

import fresh_create
import fresh_exchange
import fresh_queue as q
from swg_test_studio import parity,driver_claim
from swg_test_studio.pull_board import fingerprint,require
import fresh_input
import fresh_volume as volume220

RECIPES={
    "medic727": ("fresh_medic","ordinary_worker727.mjs","medic725"),
    "palace77": ("fresh_palace","ordinary_worker727.mjs","palace723"),
    "scout1002": ("fresh_scout","fresh_scout.mjs","scout1002"),
    "jedi89": ("fresh_jedi","fresh_jedi.mjs","jedi89"),
    **{recipe:("host838","operator838.mjs",recipe)
       for recipe in ("burst400","cache68imperial","cache68rebel")},
}


_WORLD_EVENTS = ("connecting","authorizing","selecting","loading","ready","objects",
                 "reply","failed","leaving","loggedOut","disconnected","cancelled")


class _WorldFrames:
    """Keep only the typed expectation and category on a startup stop."""
    def receive(self, event, timeout=90):
        if not isinstance(event,str) or event not in _WORLD_EVENTS or self.matched_clocks >= 2:
            return super().receive(event,timeout)
        self.world_expected=event
        self.world_received="unknown"
        message=super().receive(_WORLD_EVENTS,timeout)
        self.world_received=message["event"]
        if self.world_received=="failed":
            reason=message.get("reason")
            self.world_stop=reason if reason in ("phase","population","actor","placement","control") else "other"
        if self.world_received!=event:
            raise ValueError("Unexpected World event")
        return message


def _peer(node,worker,folder,slot,window):
    spec=spec_from_file_location("swg_test_studio._fresh",parity.__file__)
    local=module_from_spec(spec)
    spec.loader.exec_module(local)
    local.WORKER=worker
    class Peer(_WorldFrames,local.Peer):
        pass
    return Peer(node,folder,slot,window)


def _task(j,role="actor"):
    scoped="phase825" in j
    require(scoped or role=="actor","wrong ordinary role")
    slot=j["bindings"][role]
    birth=j["births"][role] if scoped else j["birth"]
    task=dict(id=j["id"],attempt=j["attempt"],kind="ordinary",plan_kind="protocol",tester=j["tester"],
              mode=j["recipe"] if scoped else RECIPES[j["recipe"]][2],slot=slot,scene="tatooine",expires=j["plan"]["expires"],
              profile=birth["profile"],actor_binding=birth["actor"][6:],scope766="C766AUTO",
              scope=j["authorization_sha"],setup=j["baseline"]["setup"],build=j["baseline"]["build"],
              player_utility=j["deployment"]["player"],generation=j["generation"])
    if scoped:
        task["role"]=role
    if j["recipe"]=="medic727":
        task["command"]="me_reckless_stimulation_1"
    if j["recipe"]=="palace77":
        task["cohort"]="unclassified"
    return dict(task,digest=fingerprint([task,birth["creation_receipt_sha"],j["locks"]]))


def _admit(ctx,j,profile):
    require("phase825" not in j,"expected a single standard actor")
    return admit_profiles(ctx,j,{j["bindings"]["actor"]:profile})


def admit_profiles(ctx,j,profiles):
    """Register the whole operation in a single shared driver claim."""
    from fresh_peer import _grant
    slots=list(j["bindings"].values())
    def matched(row):
        births=row.get("births") if "phase825" in row else {"actor":row["birth"]}
        return (set(profiles)==set(slots) and row["bindings"]==j["bindings"]
                and set(births)==set(j["bindings"])
                and all(births[k]["profile"]==fingerprint(profiles[s])
                        for k,s in j["bindings"].items()))
    require(matched(j),"unmatched ordinary role")
    owner=dict(operation=secrets.token_hex(16),pool=slots,pid=os.getpid(),
               server_sha256=j["baseline"]["build"],**parity.stamp())
    args=ctx,j["id"],j["attempt"]
    with q.transaction(*ctx) as (_,state):
        current=q._current(ctx,state,*args[1:])
        require(current==j,"changed birth")
        grant=_grant(state,current)
    resources=driver_claim.actual_resources(profiles,[])
    driver_claim.enter(parity.LEASE,owner,grant,profiles,[])
    try:
        q.supervisor(*args,owner)
    except BaseException:
        driver_claim.leave(parity.LEASE,owner,j["attempt"])
        raise

    def guard():
        now=q.check(*args)
        require(now.get("birth")==j.get("birth") and now.get("births")==j.get("births")
                and matched(now) and now.get("driver_owner")==owner and now["driver_active"]
                and now["locks"]==grant["locks"]
                and now["stage"]!="observed","changed active operation")
        with driver_claim.gate(parity.LEASE):
            book=driver_claim.manifest(parity.LEASE)
            require(book["shared_v1"]==grant["group"] and book["members"][owner["operation"]]==dict(
                owner=owner,attempt=j["attempt"],private=resources,world=False,locks=j["locks"]),
                "lost disposable lease")
        return True
    return owner,guard


def _receipt(recipe,obs):
    # Only a completed ticket observation can support a verdict. Never derive
    # an observed value from the recipe or equate ready with a passing result.
    if recipe=="medic727":
        result=obs.get("measurement") or {}
        return (obs.get("sent") is True and result.get("fault") is None and result.get("failed") is not True
                and result.get("requestedRank")==1 and isinstance(result.get("delta"),dict)
                and result.get("command")=="me_reckless_stimulation_1"
                and result.get("after") is not None)
    return obs.get("measured") is True


def _local():
    import enter616
    require(not any(os.getenv(k) for k in ("SSH_TTY","SSH_CLIENT","SSH_CONNECTION")),
            "use the ordinary local foreground tester terminal")
    enter616._terminal()
    require(not enter616._ready(),"wait for the actual Enter World prompt")
    require(os.environ.get("DOCKER_CONTEXT",fresh_exchange._CONTEXT)==fresh_exchange._CONTEXT
            and (not os.getenv("DOCKER_HOST") or os.environ["DOCKER_HOST"].startswith("unix:///")),
            "wrong local operator context")


def _preflight(root,j,work,library):
    _local()
    require(j["recipe"] in RECIPES, "No accepted common operator for this recipe")
    adapter,script,_=RECIPES[j["recipe"]]
    worker=Path(__file__).with_name(script)
    module=import_module(adapter)
    require(worker.is_file() and callable(module.run),"adapter missing")
    base=Path(work).absolute()
    require(base.resolve(strict=True)==base and base!=root and root not in base.parents,"private operator folder")
    parity.private(base,True)
    lib=Path(library).resolve(strict=True)
    require(all(hashlib.sha256((lib/k).read_bytes()).hexdigest()==v for k,v in parity.HASHES.items()),
            "different client library")
    require(volume220._descriptor(root)["generation"]==j["generation"],"different operator descriptor")
    node=parity.runtime()
    fresh_create.local_route(node)
    return base,lib,module,worker,node


def _check_shared_driver(grant):
    """Refuse a known conflict before creating an identity.

    This is only a read under the membership lock. The authoritative admission
    still runs after birth with the actual account and actor commitments.
    """
    with driver_claim.gate(parity.LEASE):
        try:
            parity.LEASE.lstat()
        except FileNotFoundError:
            return
        book=driver_claim.manifest(parity.LEASE)
        require(book["shared_v1"]==grant["group"],"different-driver-group")
        for other in book["members"].values():
            require(not other["world"] and other["attempt"]!=grant["attempt"]
                    and set(other["locks"]).isdisjoint(grant["locks"]),"held-driver-resource")


def run(ctx,case,attempt,work,library):
    # Reject wrong users and incomplete inputs before spending the assignment.
    args=ctx,case,attempt
    with q.transaction(*ctx) as (_,state):
        prior=state["fresh766"][case]
        require(prior["tester"]==ctx[1] and prior["status"]=="assigned"
                and prior["attempt"]==attempt,"wrong or spent offer")
        q._check(ctx[0],state,prior)
        from fresh_peer import _grant
        grant=_grant(state,prior)
    base,lib,adapter,worker,node=_preflight(ctx[0],prior,work,library)
    _check_shared_driver(grant)
    j=q.begin(*args)
    if "phase825" in j:
        return adapter.run(ctx,j,base,lib,worker,node)
    task_ticket=q.ticket(ctx,j)
    folder=base/("fresh-"+attempt)
    slot=j["bindings"]["actor"]
    peer=exchange=owner=None
    stage="creation"
    result=dict(measured=False,issue=None)
    try:
        folder.mkdir(mode=0o700)
        q.check(*args)
        birth=fresh_create.create(task_ticket,folder,lib)
        if birth["status"]!="created":
            result.update(issue="creation-"+birth["reason"],creation_state=birth["status"])
        else:
            stage="created-roster"
            profile=parity.profile_set(folder,(slot,))[slot]
            j=q.birth(*args,birth,profile)
            task=_task(j)
            stage="reserve-actor"
            owner,guard=_admit(ctx,j,profile)
            stage="enter-world"
            entry=fresh_input.select(task,guard)
            stage="arm-setup"
            exchange=fresh_exchange.Exchange(task_ticket,profile,j["birth"],guard)
            exchange.arm()
            guard()
            run_dir=folder/owner["operation"]
            run_dir.mkdir(mode=0o700)
            stage="world"
            with parity.cancellation() as cancel:
                window=parity.Window(run_dir,False,lambda:cancel.is_set() or (folder/"cancel").exists(),
                                     task["expires"],[slot])
                window.check=guard
                window.guard()
                peer=_peer(node,worker,run_dir,slot,window)
                peer.observe(dict(root=str(lib),hashes=parity.HASHES,profile=profile,task=task,entry766=entry))
                require(peer.matched_clocks==2,"world has no clock match")
                guard()
                stage="observation"
                obs=adapter.run(task,peer,exchange,lambda step,data:q.record(*args,step,data))
                result.update(observation=obs,measured=_receipt(j["recipe"],obs),issue=obs.get("issue"))
    except (Exception,KeyboardInterrupt) as exc:
        import traceback
        frames=traceback.extract_tb(exc.__traceback__)
        spot=next((f for f in reversed(frames) if f.name not in ("require","_check")),frames[-1])
        result.update(issue=stage+"-"+type(exc).__name__,site=Path(spot.filename).name+":"+str(spot.lineno))
        if stage=="world" and peer is not None:
            result.update(last_progress=getattr(peer,"progress",None),
                          expected_event=getattr(peer,"world_expected",None),
                          received_event=getattr(peer,"world_received",None),
                          world_stop=getattr(peer,"world_stop",None),
                          matched_replies=getattr(peer,"matched_clocks",0))
    finally:
        if exchange is not None:
            result["receipts"]={k:getattr(exchange,k,None) for k in ("request_sha","setup_sha","cast_sha","bonus_sha")}
            hold=getattr(exchange,"hold",None)
            if hold:
                result["hold"]=hold
        try:
            q.observed(*args,result)
        finally:
            end=dict(world_entered=None,process_ended=True,ordinary_logout=False,frame=None)
            if peer is not None:
                import fresh_peer as ordinary727
                try:
                    end["ordinary_logout"]=ordinary727._end(peer)
                except Exception:
                    pass
                end.update(process_ended=peer.process.poll() is not None,frame=getattr(peer,"exit_frame",None),
                           world_entered=True if getattr(peer,"matched_clocks",0)==2 else None)
            else:
                end["world_entered"]=False
    return q.retired(*args,end,owner)
