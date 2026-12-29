"""Single ordinary nonmayor radial on a temporary isolated Tatooine site."""
from pathlib import Path
import re
from .fixture738 import PLAYER_SHA, private_profile, read_private, write_private
from .pull_board import fingerprint, require, sha, verify

from .legacy import BANNER_REQUEST as CASE
APPROVAL = dict(path="approvals/W3-636-beta-A1851.md",
                sha256="b18b8b476d39c2071e5640a887db088368d47ccd9d4ba5396b81d3dc33a8f03f")


def compose(raw, scope, character):
    require(sha(raw)==PLAYER_SHA and re.fullmatch("[a-f0-9]{32}",scope) and
            re.fullmatch("[1-9][0-9]{0,18}",character), "Wrong player source or beta binding")
    source=raw.decode("utf8")
    nl="\r\n" if "\r\n" in source else "\n"
    for hook in ("Login","Logout"):
        signature=f"    public int On{hook}(obj_id self) throws InterruptedException"+nl+"    {"
        require(source.count(signature)==1, "Unexpected player entry")
        pos=source.index(signature)+len(signature)
        if hook=="Login":
            end=source.index(nl+"    }",pos)
            pos=source.rindex("        return SCRIPT_CONTINUE;",pos,end)
            insert="        if (!ctsDisconnectRequested) b636Login(self);"+nl
        else:
            insert=nl+"        b636Logout(self);"
        source=source[:pos]+insert+source[pos:]
    pos=source.rindex("}")
    helper=Path(__file__).with_name("banner636.java.inc").read_text()
    helper=helper.replace("@SCOPE@",scope).replace("@OWNER@",sha((scope+":"+character).encode()))
    return (source[:pos]+helper.replace("\n",nl)+source[pos:]).encode()


def prepare(root,state,worker,job,attempt,directory,base,out):
    require(job["id"]==CASE and worker["actor"]==job.get("tester")=="W3" and
            job["status"]=="running" and job["attempt"]==attempt and not state["paused"]
            and job["plan"]["kind"]=="preflight" and job["plan"].get("designated")=="W3"
            and "beta" in worker["slots"] and not state.get("banner636"),
            "Use W3's named 636 preflight once on the registered beta")
    from .pull import check_current
    check_current(root,state,job)
    verify(root,APPROVAL,{"approvals"})
    profile=private_profile(directory,"beta")
    require(profile["scene"]=="tatooine" and
            fingerprint(profile)==state["setup"]["slots"]["beta"]["profile"], "Wrong beta identity")
    dest=Path(out).absolute()
    require(dest.resolve()==dest and root not in dest.parents and dest.name=="base_player.java",
            "Private output outside the board required")
    digest=write_private(dest,compose(Path(base).read_bytes(),attempt,profile["characterId"]))
    state["banner636"]=dict(scope=attempt,source=digest,profile=fingerprint(profile))
    return dict(original=PLAYER_SHA,scope=attempt,source=digest,slot="beta")


def scope(state,job,plan):
    prepared = state.get("banner636")
    require(prepared and job["id"]==CASE and plan["kind"]=="protocol" and plan["world"]
            and plan.get("designated")=="W3" and not plan.get("sequence") and plan["surface"] is None
            and list(plan["roles"].values())==[["beta"]] and plan["scenes"]==["tatooine"]
            and {"banner636","betaSite636"} <= set(plan["resources"])
            and plan["window"]["approval"]==APPROVAL and plan["window"]["source"]==prepared["source"]
            and state["setup"]["slots"]["beta"]["profile"]==prepared["profile"],
            "Use the protected original beta and approved one-banner procedure")
    return prepared


def private_spool(root,directory,scope_id):
    from .parity import private
    path=Path(directory).absolute()
    require(path.resolve()==path and path.name=="studio636-"+scope_id and root not in path.parents,
            "Use the one private 636 exchange")
    return private(path,directory=True)


def arm(root,state,actor,job,attempt,directory):
    from . import pull_realm
    from .pull import check_current
    import secrets
    require(job["status"]=="running" and job["attempt"]==attempt and actor==job["tester"]=="W3"
            and job.get("phase")=="restore" and not job.get("pending") and not state["paused"]
            and not job.get("arm636") and not job["node_started"] and job.get("checked")
            and state["now"]-job["checked_at"]<pull_realm.HEALTH_AGE and pull_realm.healthy(state),
            "Require an unspent staged W3 window and a current beta refresh")
    check_current(root,state,job)
    binding=scope(state,job,job["plan"])
    verify(root,job["transitions"][0]["after"],{"evidence"})
    verify(root,job["checked"],{"evidence"})
    folder=private_spool(root,directory,binding["scope"])
    require(not any(folder.iterdir()),"Use a clean private exchange")
    expires=min(job["plan"]["expires"],job["deadline"],state["now"]+840)
    require(expires>state["now"]+90,"Not enough time left in the approved window")
    prefix=" ".join((binding["scope"],attempt,job["realm"]["generation"],job["realm"]["build"],
                     secrets.token_hex(16),str(expires*1000)))
    digest=write_private(folder/"arm.permit",prefix.encode())
    job["arm636"]=dict(scope=binding["scope"],arm=digest,expires=expires)
    return job["arm636"]


class Exchange:
    """Local end of W3's private create-once transport. No client or server controls."""
    def __init__(self,root,folder,spec,attempt,character):
        import time
        permit=spec["banner"]
        self.folder=private_spool(root,folder,permit["scope"])
        self.prefix=read_private(self.folder/"arm.permit")
        self.attempt,self.character=attempt,character
        self.session=self.item=self.bag=self.initial=None
        self.sent=False
        self.proof={}
        self.menu="unknown"
        self.deadline=permit["expires"]
        require(sha(self.prefix.encode())==permit["arm"] and self.prefix.split()[:4]==
                [permit["scope"],attempt,spec["generation"],spec["build"]] and
                self.deadline>time.time()+80 and not (self.folder/"issue.permit").exists()
                and not (self.folder/"hold").exists(),"Stale or already used banner exchange")

    def marker(self, action, permit):
        use = self.folder / (action+".used")
        require(read_private(use) == sha(permit.encode()), "Wrong helper consumption marker")

    def receipt(self,stage,guard,seconds):
        import time
        until=time.monotonic()+seconds
        path=self.folder/(stage+".receipt")
        returned=self.folder/"new-id.receipt"
        required=[path, self.folder/"arm.used"]
        if stage!="ready":
            required.extend((returned, self.folder/"issue.used"))
        while not all(f.exists() for f in required):
            guard()
            require(not (self.folder/"hold").exists() and time.monotonic()<until,
                    "No complete authoritative "+stage+" receipt")
            time.sleep(.1)
        guard()
        require(not (self.folder/"hold").exists(), "Helper reported unresolved state")
        self.marker("arm", self.prefix)
        if stage!="ready":
            self.marker("issue", "issue "+self.proof["ready"])
        raw=read_private(path)
        require(raw.startswith(self.prefix+" "), "Receipt for another attempt")
        session,step,actor,bag,item,inventory,space,site,city,exists,mayor=raw[len(self.prefix)+1:].split(" ")
        require(re.fullmatch("[0-9a-f]{32}",session) and stage==step and actor==self.character
                and re.fullmatch("[1-9][0-9]{0,18}",bag) and actor!=bag and int(bag)<2**63
                and re.fullmatch("[0-9a-f]{64}",inventory) and re.fullmatch("[0-9a-f]{64}",site)
                and re.fullmatch("[1-9][0-9]*",space) and int(city)<=0 and exists==mayor=="false",
                "Invalid banner identity, location or authority")
        snapshot=(session,actor,bag,inventory,space,site,city)
        if stage=="ready":
            require(self.initial is None and item=="0","Not a clean initial inventory")
            self.initial=snapshot
            self.bag=bag
        else:
            require(snapshot==self.initial and re.fullmatch("[1-9][0-9]{0,18}",item)
                    and item not in (bag,actor) and int(item)<2**63
                    and (not self.item or item==self.item), "Changed session, site or inventory")
            require(read_private(returned)==raw.replace(" "+step+" "," returned ",1),
                    "Returned banner identity changed")
            self.item=item
        self.proof[stage]=sha(raw.encode())
        return self.proof[stage]

    def perform(self,peer,window,lease,owner,check):
        import time
        from . import driver_claim
        ready=self.receipt("ready",window.guard,35)
        peer.send("interact")
        watch=peer.receive("interaction",10)
        require(watch.get("watching")==sha((self.attempt+":"+self.bag).encode())
                and watch.get("actor_ready") is True, "Wrong beta or direct inventory")
        check()
        window.guard()
        require(time.time()+65<self.deadline and not (self.folder/"hold").exists(),
                "Insufficient or interrupted issue window")
        self.marker("arm", self.prefix)
        require(sha(read_private(self.folder/"ready.receipt").encode())==ready,
                "Changed helper execution evidence")
        self.sent=True
        write_private(self.folder/"issue.permit",("issue "+ready).encode())
        self.receipt("issued",window.guard,28)
        driver_claim.extend_item(lease,owner,self.attempt,self.item,self.bag)
        check()
        window.guard()
        peer.send("banner636 "+self.item)
        result=peer.receive("interaction",15)
        require(result.get("tag")==sha((self.attempt+":"+self.item).encode())
                and result.get("actor_ready") is True and result.get("menu111") in
                ("absent","enabled","disabled","unknown","invalid"),"Wrong menu response")
        self.menu=result["menu111"]

    def restore(self):
        # After cancellation never issue or inspect. The Java helper independently
        # removes its exact item on timeout while the ordinary client stays connected.
        if not self.sent:
            return dict(issued=False)
        if "issued" in self.proof:
            try:
                write_private(self.folder/"remove.permit",("remove "+self.proof["issued"]).encode())
            except OSError:
                # Never retry an uncertain write. Wait for authoritative timed removal.
                pass
        self.receipt("absent",lambda:None,75)
        require(not (self.folder/"hold").exists(),"Helper reported unresolved state")
        return dict(issued=True,tag=sha((self.attempt+":"+self.item).encode()),menu111=self.menu,
                    city=int(self.initial[-1]),city_exists=False,mayor=False,direct=True,
                    restored=True,receipts=self.proof)
