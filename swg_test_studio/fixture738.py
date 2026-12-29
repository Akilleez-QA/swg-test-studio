"""One fresh bandolier on an independently identified original test profile.

Never enumerate a profile directory or put a character or object ID on the board.
Only the authenticated, active tester can operate the private workflow.
"""
from pathlib import Path

from .legacy import BANDOLIER_REQUEST as CASE
from . import parity
from .pull_board import fingerprint, require

ITEM = "item_event_lifeday_bandolier"


def private_profile(directory, slot):
    require(slot in parity.SLOTS, "Original four slots only")
    folder = Path(directory).absolute()
    require(folder.resolve(strict=True) == folder, "Use the exact private directory")
    return parity.profile_set(folder, (slot,))[slot]


def bind(state, worker, job, directory, slot):
    require(job["id"] == CASE and job["plan"]["kind"] == "preflight"
            and "bind738" in worker["capabilities"] and "bind738" in job["plan"]["requires"]
            and job["plan"].get("designated") == worker["actor"] and slot in worker["slots"],
            "Use a named, authorized original-slot enrollment proof")
    require(not state.get("original738"), "Original owner already bound")
    owner = private_profile(directory, slot)
    require(owner["scene"] == "tatooine", "Wrong original scene")
    proof = dict(slot=slot,profile=fingerprint(owner))
    state["original738"] = dict(proof, attempt=job["attempt"], tester=worker["actor"])
    job["original738"] = proof
    return proof

# From the reviewed W8 offline source contract. No binary rewriting, direct
# player data edits, ad-hoc source search or generic item creation interface.
PLAYER_SHA = "81bc3beb71e4788954b713aa8513767017c7b6537bd3ab29ce71440f38cb4039"
STAGES = ("arm", "issue", "inspect", "checked", "remove", "verify")
RECEIPTS = ("ready", "issued", "before", "after", "pending", "absent")


def compose(base, scope, character):
    """Build only the two guarded hook insertions, preserving both normal bodies."""
    from .pull_board import sha
    import re
    require(re.fullmatch("[0-9a-f]{32}",scope) and re.fullmatch("[1-9][0-9]{0,18}",character),
            "Invalid private binding")
    snippet = Path(__file__).with_name("fixture738.java.inc").read_text()
    snippet = snippet.replace("@SCOPE@",scope).replace("@OWNER@",sha((scope+":"+character).encode()))
    text = base.decode("utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    require("studio738Deferred" not in text and text.rstrip().endswith("}"), "Unexpected player script")
    for hook in ("Login","Logout"):
        sig = f"    public int On{hook}(obj_id self) throws InterruptedException"+newline+"    {"
        require(text.count(sig)==1, "Unexpected player hook")
        start = text.index(sig)+len(sig)
        end = text.index(newline+"    }",start)
        if hook=="Login":
            insert=text.rindex("        return SCRIPT_CONTINUE;",start,end)
            text=text[:insert]+"        if (!ctsDisconnectRequested) s738Login(self);"+newline+text[insert:]
        else:
            text=text[:start]+newline+"        s738Logout(self);"+text[start:]
    pos=text.rindex("}")
    return (text[:pos]+snippet.replace("\n",newline)+text[pos:]).encode("utf-8")


def write_private(path, body):
    import os
    from .pull_board import sha
    parity.private(path.parent, directory=True)
    with os.fdopen(os.open(path,os.O_CREAT|os.O_WRONLY|os.O_EXCL|os.O_NOFOLLOW,0o600),"wb") as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
    return sha(body)


def prepare(state, worker, job, directory, base, out):
    from .pull_board import sha
    origin = state["original738"]
    require(job["id"]==CASE and job["plan"]["kind"]=="preflight" and
            job["plan"].get("designated")==worker["actor"] and "prepare738" in worker["capabilities"]
            and "prepare738" in job["plan"]["requires"] and origin["slot"] in worker["slots"],
            "Preparation requires a separate authorized source task")
    owner=private_profile(directory,origin["slot"])
    require(fingerprint(owner)==origin["profile"], "Profile changed since original enrollment")
    path=Path(out).absolute()
    require(path.resolve()==path and path.name=="base_player.java" and
            Path(state["root"]) not in path.parents, "Use a private output outside board")
    raw=Path(base).read_bytes()
    require(sha(raw)==PLAYER_SHA,"Source differs from reviewed original")
    source=compose(raw,origin["attempt"],owner["characterId"])
    digest=write_private(path,source)
    state["source738"]=digest
    return dict(source=digest,original=PLAYER_SHA,scope=origin["attempt"],slot=origin["slot"])


def check_plan(state, job, plan):
    origin=state.get("original738")
    require(job["id"]==CASE and origin and plan["kind"] in {"manual","gui","protocol","node"}
            and not plan.get("sequence") and plan["roles"]=={"fresh":[origin["slot"]]}
            and plan["scenes"]==["tatooine"] and "fixture738" in plan["requires"]
            and plan.get("designated") and "bandolier738" in plan["resources"]
            and state["setup"]["slots"][origin["slot"]]["profile"]==origin["profile"]
            and plan["fixture738"]==state["source738"], "Wrong one-item scope or original owner")


def read_private(path):
    require(parity.private(path).stat().st_size<=2048,"Unexpected receipt size")
    return path.read_text(encoding="ascii")


def validate_chain(folder, context, owner, count, now):
    """Read only the private, create-once service records. Never derive a positive
    measurement from a request or from an absent receipt."""
    import re
    from .pull_board import sha, hex_digest
    require(not (folder/"hold").exists(), "Worker reported uncertain fixture state")
    expected=context["prefix"]
    records={}
    previous=0
    for i, label in enumerate(RECEIPTS[:count]):
        row=read_private(folder/(label+".receipt"))
        require(row.startswith(expected+" "),"Wrong operation or service generation")
        fields=row[len(expected)+1:].split(" ")
        require(len(fields)==9, "Malformed receipt")
        session,step,actor,bag,item,baseline,free,children,observed=fields
        require(re.fullmatch("[0-9a-f]{32}",session) and step==label and actor==owner
                and re.fullmatch("[1-9][0-9]{0,18}",bag) and bag!=owner and int(bag)<2**63
                and hex_digest(baseline) and free.isdecimal() and int(free)>0,
                "Invalid identity, baseline or capacity")
        require(observed.isdecimal() and previous<int(observed)<=now+1000 and
                context["armed"]<=int(observed)<context["expiry"], "Stale server receipt")
        previous=int(observed)
        if i==0:
            require(item=="0" and children=="baseline","Need before snapshot")
            identity=(session,actor,bag,baseline,free)
        else:
            require(identity==(session,actor,bag,baseline,free),"Session, ownership or inventory changed")
            require(re.fullmatch("[1-9][0-9]{0,18}",item) and int(item)<2**63 and item not in (actor,bag)
                    and children==("absent" if label=="absent" else "0"), "Wrong item or child evidence")
            if i==1:
                created=item
                require(read_private(folder/"new-id.receipt")==expected+" "+session+" "+item,
                        "Need exact newly returned object")
            require(item==created,"Replacement object")
        if label!="absent":
            action=STAGES[i]
            require(read_private(folder/(action+".used"))==context["permits"][action],
                    "Wrong private challenge or missing consumption")
        records[label]=sha(row.encode())
        if label in context["records"]:
            require(records[label]==context["records"][label],"Previously reviewed receipt changed")
    context["records"]=records
    return session, item, baseline


def proof(root, job, ref, stage, tag, required):
    from .pull_board import verify
    from .store import read_json
    verify(root,ref,{"evidence"})
    require(ref["path"].startswith("evidence/"+job["attempt"]+"/"), "Wrong attempt evidence")
    doc=read_json(root/ref["path"])
    generation = job.get("temporary738", {}).get("generation", job["realm"]["generation"])
    require(all(doc.get(k)==job[k] for k in ("id","attempt","tester","bindings"))
            and doc.get("generation")==generation and doc.get("stage")==stage
            and doc.get("item_tag")==tag and all(doc.get(k) is True for k in required),
            "Missing independent operator verification")
    return doc


def step(root,state,job,folder,action,approval):
    from .pull_board import sha
    from . import pull_realm
    plan=job["plan"]
    check_plan(state,job,plan)
    require(action in (*STAGES,"view","watch") and job.get("checked") and pull_realm.healthy(state)
            and state["now"]-job["checked_at"]<pull_realm.HEALTH_AGE,"Need current verified service")
    if "window" in plan:
        require(job["phase"] == "restore" and not job["pending"] and len(job["transitions"]) == 1,
                "One loaded temporary helper required")
    original=state["original738"]
    owner=private_profile(folder,original["slot"])
    require(fingerprint(owner)==original["profile"],"Unexpected original owner")
    folder=Path(folder).absolute()/("studio738-"+original["attempt"])
    parity.private(folder,directory=True)
    require(root not in folder.resolve().parents and folder.resolve()==folder,"Private spool required")
    now=state["now"]*1000
    observer = plan["kind"] == "node"
    if observer:
        from .view738 import spool_pin
        pin = spool_pin(folder.parent, job["attempt"])
        if action != "arm":
            require(job["driver_active"] and job["temporary738"]["spool"] == pin,
                    "Use the same active supervisor and private spool")
    if action=="arm":
        require(not state.get("armed738") and not any(folder.iterdir()),"One lifetime, one empty spool")
        doc=proof(root,job,approval,"arm",None,("original_owner","ordinary","scope_verified",
            "approved_rollback","no_pending_work","no_competing_session"))
        staged = job["transitions"][0] if "window" in plan else {}
        if "mounted_helper" in staged:
            from .pull_board import verify
            verify(root, staged["after"], {"evidence"})
            require(observer and staged["generation"] == job["realm"]["generation"]
                    and staged["mounted_helper"] == doc.get("mounted_helper") == plan["window"]["helper"]
                    and doc.get("mount_verified") is True and doc.get("loaded_build_verified") is not True,
                    "Arm only the verified mount for the one observed connection")
        else:
            require(doc.get("loaded_build_verified") is True, "Verify active build before arming")
        require(doc.get("source")==plan["fixture738"],"Wrong helper source")
        expiry=min(job["deadline"],plan["expires"],state["now"]+840)*1000
        require(expiry-now>=120000,"Insufficient verified window")
        request=" ".join([original["attempt"],job["attempt"],job["realm"]["generation"],str(expiry)])
        state["armed738"]=job["attempt"]
        context=job["temporary738"]=dict(prefix=request,generation=job["realm"]["generation"],expiry=expiry,armed=now,records={},
                                        permits={},proofs=[approval],next="issue",tag=None)
    else:
        context=job["temporary738"]
        require(now < context["expiry"] and state["armed738"] == job["attempt"],
                "Expired or replaced temporary fixture")
        if action == "watch":
            require(observer and context["next"] == "issue" and not context.get("watch"),
                    "A fresh pre-issue Node baseline is required")
            validate_chain(folder,context,owner["characterId"],1,now)
            context["watch"] = context["records"]["ready"]
            return dict(stage="watch", ready=context["watch"])
        if action=="view":
            require(context["next"]=="checked" and not context.get("view"),"Wrong observation point")
            validate_chain(folder,context,owner["characterId"],3,now)
            context["view"]=context["records"]["before"]
            return dict(stage="view",before=context["view"],item_tag=context["tag"])
        require(state["armed738"]==job["attempt"] and context["next"]==action,"Out-of-order or replayed stage")
        n=STAGES.index(action)
        session,item,baseline=validate_chain(folder,context,owner["characterId"],6 if action=="verify" else n,now)
        if action=="inspect":
            context["tag"]=sha((job["attempt"]+":"+item).encode())
        if action=="issue":
            if observer:
                require(context.get("watch") and context.get("watching")==job["driver_owner"]["operation"],
                        "Wait for verified same-connection admission")
            doc=proof(root,job,approval,action,None,("session_matches","initialization_complete","space_verified",
                                                "active_tables_verified","unchanged_inventory"))
            if "window" in plan and "mounted_helper" in job["transitions"][0]:
                # validate_chain just rechecked the exact arm.used digest, generation,
                # original character, unmodified inventory baseline and live session.
                require(observer and doc.get("loaded_build_verified") is True
                        and doc.get("helper_ready_sha256") == context["watch"] == context["records"]["ready"],
                        "Verify the running helper from this session before issue")
                context["execution"] = dict(ready=context["watch"], arm=context["permits"]["arm"])
        if action=="checked":
            doc=proof(root,job,approval,action,context["tag"],("same_item","inspection_concluded",
                                        "no_transfer","no_mutation"))
            require(context.get("view") and doc.get("before")==context["view"],"Verify before inspection")
            require(doc.get("observation") in ("pass","fail","inconclusive","aborted"),"Missing result")
            if observer:
                measured = context.get("measurement")
                require(measured and doc.get("measurement") == fingerprint(measured) and
                        doc["observation"] in (measured["outcome"], "aborted"),
                        "Independent review must reference this observation and respect its result")
            context["outcome"]=doc["observation"]
        if action=="remove":
            proof(root,job,approval,action,context["tag"],("exact_new_item","empty_rechecked",
                                                            "no_other_inventory_change","safe_removal"))
        if action=="verify":
            proof(root,job,approval,action,context["tag"],("same_authority","later_turn","absence_verified",
                                                           "no_pending_operation","remaining_state_unchanged"))
        if action!="inspect":
            context["proofs"].append(approval)
        if action=="verify":
            context.update(next="complete",chain=fingerprint(context["records"]))
            return dict(stage="complete",item_tag=context["tag"],chain=context["chain"],
                        scope="Exact item gone and remaining inventory unchanged.")
        cutoff=min(now+60000,context["expiry"],job["deadline"]*1000)
        require(cutoff-now>=10000, "Insufficient stage time")
        request=" ".join([context["prefix"],session,action,item,baseline,str(cutoff)])
        context["next"]=STAGES[n+1]
    if observer and action == "arm":
        context["spool"] = pin
    context["permits"][action]=write_private(folder/(action+".permit"),request.encode("ascii"))
    return dict(stage=action,permit_sha256=context["permits"][action],item_tag=context["tag"],
                next=context["next"])


def settlement(root,job,data):
    from .pull_board import verify
    current=job.get("temporary738")
    if not current:
        require(data["outcome"] in ("blocked","aborted"),"No original fixture session")
        return
    if data["outcome"] == "blocked" and "issue" not in current["permits"] and not job["driver_active"]:
        return
    if data["outcome"]=="aborted" and current["next"]!="complete":
        doc=proof(root,job,data["evidence"],"reconciled",current["tag"],
                  ("ordinary","no_live_intent","no_pending_operation","remaining_state_unchanged"))
        require((current["next"]=="issue" and doc.get("never_issued") is True) or
                (current["tag"] and doc.get("receipted_id_absent") is True),
                "No recovery on an uncertain returned identity")
        return
    require(current["next"]=="complete","Hold until verified exact cleanup")
    for ref in current["proofs"]:
        verify(root,ref,{"evidence"})
    final=proof(root,job,data["evidence"],"settled",current["tag"],
                ("remaining_state_unchanged",))
    if job["plan"]["kind"] == "node":
        require(final.get("measurement") == fingerprint(current["measurement"]),
                "Missing matching single-session observation digest")
    require(final.get("chain")==current["chain"] and
            (data["outcome"]!="pass" or current["outcome"]=="pass"),
            "Evidence does not support this result")
