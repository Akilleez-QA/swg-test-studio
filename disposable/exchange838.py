"""Private, create-once C838 lanes. No host, account, or gameplay control.

One authenticated caller owns both Burst roles and their driver membership.
The caller computes arms from actual current evidence, reserves the operation
on the signed queue, and verifies recipe fields before using returned bytes.
"""
import time
import re
import fresh_exchange as x
import burst825
import cache825
from swg_test_studio.model import loads

M820 = "dc3ec436128c6aa2c15be67eb9ddab44630dbc9a7d5b1e832862f7f586005d92"
_check = x._check
ACTIVE = {"inside","outside","cave","return"}


def validate(t,p,b):
    _check(type(t) is dict and set(t)==x._TICKET | {"role"}
           and type(p) is dict and set(p)=={"username","characterId","scene"}
           and type(b) is dict and set(b)==x._BIRTH and t["generation"]!=M820)
    if t["id"]=="Controller-P09-400":
        plan=burst825.requirements(t["id"],{})
        _check(t["role"] in ("actor","partner"))
        setup=plan["setup"]["roles"][t["role"]]
    else:
        _check(t["id"]=="Controller-P09-68" and t["role"]=="actor"
               and t["recipe"] in ("cache68imperial","cache68rebel"))
        plan=cache825.requirements(t["id"],{},route="Imperial" if t["recipe"]=="cache68imperial" else "Rebel")
        setup=plan["setup"]
    _check(t["tester"]==plan["tester"] and t["recipe"]==plan["recipe"])
    return x._validate_owner(t,p,b,plan,setup["profession"])


class Lane(x.Exchange):
    validate=staticmethod(validate)

    def __init__(self,ticket,profile,birth,guard):
        super().__init__(ticket,profile,birth,guard)
        self._serial=int(ticket["role"]=="partner")
        self._prior={}
        self._last=[]
        self._timeline=0
        self._role=ticket["role"]
        self._order=(["setup","inside","endin","outside","endout"] if self._serial else
                     ["setup","inside","goin","endin","outside","goout","endout"]
                     if ticket["recipe"]=="burst400" else ["setup","cave","return"])

    def pair(self, members):
        actors=[members[k]["actor"] for k in ("actor","partner")]
        permits=[members[k]["permit_sha"] for k in ("actor","partner")]
        _check(self._ticket["recipe"]=="burst400" and self._last==[] and
               actors[self._serial]==self._actor and permits[self._serial]==self.request_sha)
        self._last=dict(actors=actors,permits=permits,pins=[])

    def chain(self):
        return tuple(self._last["pins"])

    def member(self):
        _check(self._phase and self._current()==self._target)
        t=self._ticket
        return dict(actor=self._actor,recipe=t["recipe"],tester=t["tester"],attempt=t["attempt"],
                    generation=t["generation"],nonce=self._nonce,created_ms=self._created,
                    issued_ms=self._start,expires_ms=self._end,permit_sha=self.request_sha,
                    proof_sha=x._sha(self._proof))

    def self(self,index):
        """One bounded exterior readback after an actual ordinary step or stop."""
        with self._lock:
            _check(self._phase=="cave" and self._order[0]=="cave" and
                   type(index) is int and index==len(self._last)+1<=2048)
            self._phase=None
            self.hold="approach-publication-unknown"
            self._arm="|".join(("A766",self.request_sha,self._nonce,self.setup_sha,str(index)))
            self._issued=x._ms()
            _check(self._call("arm","approach")== (None,False))
            self.hold="approach-receipt-unknown"
            limit=time.monotonic()+6
            while True:
                _check(time.monotonic()<limit)
                raw,used=self._call("poll","approach")
                if raw is not None:
                    break
                time.sleep(.05)
            r=loads(raw,max_bytes=4096)
            _check(not used and time.monotonic()<limit and type(r) is dict and
                   set(r)==x._ENVELOPE | set("index read_sha scene parent local world yaw posture".split())
                   and r["status"]=="ready" and type(r["index"]) is int and r["index"]==index
                   and r["actor"]==self._actor and r["nonce"]==self._nonce and r["request_sha"]==self.request_sha
                   and all(r[k]==self._ticket[k] for k in ("recipe","attempt","generation"))
                   and x._ints(r,["observed_ms","posture"]) and self._issued<=r["observed_ms"]<=x._ms()<self._end
                   and r["observed_ms"]>self._timeline and r["read_sha"]==x._sha(self._arm)
                   and r["parent"]=="0" and r["scene"]=="tatooine" and r["posture"]==0
                   and all(type(r[k]) is list and len(r[k])==3 and x._numbers(r[k],range(3))
                           for k in ("local","world")) and x._numbers(r,["yaw"]))
            self._last.append(x._sha(raw))
            self._timeline=r["observed_ms"]
            self._arm=None
            self._phase="cave"
            self.hold=None
            return r

    def publish(self,name,arm):
        """Spend before writing even when the reply is uncertain."""
        with self._lock:
            _check(name in ACTIVE and self._phase==name and self._order[0]==name)
            self._phase=None
            self.hold=name+"-publication-unknown"
            fields=arm.split("|")
            if name in ("inside","outside"):
                _check(len(fields)==8 and fields[0]=="B838" and fields[3]==name
                       and all(x._hex(fields[i]) for i in (1,2,4,5,7))
                       and fields[1]!=fields[2] and fields[1+self._serial]==self.request_sha
                       and fields[4+self._serial]==x._sha(self._prior["setup.json" if name=="inside" else "endin.json"])
                       and re.fullmatch("[1-9][0-9]{0,9}",fields[6]) and int(fields[6])<=0xffffffff)
            else:
                prev,masks=("setup.json",["1f08","0007"]) if name=="cave" else ("cave.json",["1e08","0107"])
                _check(len(fields)==8 and fields[:5]==["C838",self.request_sha,self._nonce,name,x._sha(self._prior[prev])]
                       and fields[5:7]==masks and x._hex(fields[7]))
            self._arm=arm
            self._issued=x._ms()
            _check(self._call("arm",name)==(None,False))
            self.hold=name+"-result-unknown"
            self._phase="await-"+name
            return x._sha(arm)

    def receive(self,name):
        """Read an exact original response. No republish on timeout or refusal."""
        with self._lock:
            _check(self._order and name==self._order[0] and
                   self._phase==("await-"+name if name in ACTIVE else name))
            self._phase=None
            self.hold=name+"-receipt-unknown"
            cutoff=time.monotonic()+(self._end-x._ms())/1000
            while True:
                _check(time.monotonic()<cutoff)
                raw,used=self._call("poll",name)
                if raw is not None:
                    break
                if used and name in ACTIVE | {"setup"}:
                    self.hold=name+"-consumed-result-unknown"
                time.sleep(.1)
            self.hold=name+"-receipt-unverified"
            row=loads(raw,max_bytes=4096)
            _check(used and type(row) is dict and x._ENVELOPE<=set(row)
                   and row["actor"]==self._actor and row["nonce"]==self._nonce
                   and row["request_sha"]==self.request_sha and type(row["observed_ms"]) is int
                   and max(self._timeline,self._start,getattr(self,"_issued",0))<=row["observed_ms"]<=x._ms()<self._end
                   and all(row[k]==self._ticket[k] for k in ("recipe","attempt","generation")))
            if row["status"]=="hold":
                _check(set(row)==x._ENVELOPE|{"reason"} and type(row["reason"]) is str)
                self.hold=name+"-hold"
                raise ValueError(x.ERR)
            _check(row["status"]=="ready")
            if name=="setup":
                self._prior["setup.used"]=self._permit
                self.setup_sha=x._sha(raw)
            if name in ACTIVE:
                _check(row.get("arm_sha")==x._sha(self._arm) and row.get("peer_sha")==self._arm.split("|")[-1])
                self._prior[name+".arm"]=self._prior[name+".used"]=self._arm
            self._prior[name+".json"]=raw
            self._timeline=row["observed_ms"]
            self._arm=None
            self._order.pop(0)
            self._phase=self._order[0] if self._order else None
            self.hold=None
            return raw
