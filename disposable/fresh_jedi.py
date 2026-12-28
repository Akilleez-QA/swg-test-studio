"""C766AUTO / C769. Three independent J442 windows on a single fresh actor.

The caller owns admission, the setup request, the peer and ordinary exit.
Only this comparison is measured. No issue, retry or judgement for SWG-90.
"""
import hashlib
import json
import math
from pathlib import Path
import re
import time

import fresh_exchange as fresh
import jedi_feed501 as feed
import jedi_run442 as wire
import jedi_window501 as window
import fresh_volume as volume220
from swg_test_studio.pull_board import fingerprint, require

_STEPS = {"base":"fs_flurry_1", "strike":"fs_dm_1", "flurry":"fs_flurry_1"}
_CRIT = {"critical_line", "critical_chance", "critical_decrease", "lo_exclusive", "hi_inclusive"}
_DAMAGE = {"damage_line", "expertise_sum", "pre_multiplier", "multiplier"}
_ERR = "Unverified C766 Jedi comparison"


def _need(value):
    require(value, _ERR)


def _scope(task, step):
    _need(step in _STEPS)
    return fingerprint(["A766", task["digest"], task["attempt"], step])


def _task(t):
    _need(t["scope766"] == "C766AUTO" and t["id"] == "Controller-P02-89"
          and t["mode"] == "jedi89" and t["kind"] == "ordinary" and t["plan_kind"] == "protocol"
          and t["scene"] == "tatooine" and t["tester"] in ("W2","W3","W7","W8")
          and re.fullmatch("qa(?:0[1-9]|10)", t["slot"]) and fresh._hex(t["attempt"],32)
          and all(fresh._hex(t[k]) for k in ("generation","setup","actor_binding","profile","digest","player_utility","scope"))
          and t["build"] == feed.NATIVE and type(t["expires"]) is int and time.time() < t["expires"]
          and not {"actor","npc","weapon","action","entry616","arrival707","command"}.intersection(t))


def _setup(task, row, prior=None):
    _need(row["status"] == "ready" and row["recipe"] == "jedi89"
          and task["actor_binding"] == fingerprint(["object",row["actor"]])
          and all(row[k] == task[k] for k in ("attempt","generation"))
          and type(row["observed_ms"]) is int and fresh._hex(row["nonce"],32)
          and fresh._hex(row["request_sha"]))
    fresh._jedi(row, prior)
    if prior:
        _need(row["actor"] == prior["actor"] and row["nonce"] == prior["nonce"]
              and row["observed_ms"] >= prior["observed_ms"])
    return row


# J442 only. Never visit an old fixture directory or authorize setup here.
# Existing single-use window code verifies the owner, permissions, records,
# expiry and original permit bytes. The J442 path must already exist.
_CHILD = r'''
import json, time
def execute(target, prior, op, args):
    root = Path(target["cwd"])
    _need(os.path.realpath(str(root)) == str(root))
    owner = os.open(str(root), _DIRECTORY)
    st = os.fstat(owner)
    _need([st.st_dev, st.st_ino, os.geteuid()] == [target[k] for k in ("dev","ino","uid")])
    path = root / "studioJedi442"
    def identity():
        with _locked(path) as fd:
            info = os.fstat(fd)
            _need(os.path.samestat(info, path.lstat()) and os.path.samestat(st, root.lstat()))
            return [info.st_dev, info.st_ino]
    stamp = identity()
    _need(prior == stamp or prior is None and op == "clock")
    now = int(time.time()*1000)
    if op == "clock":
        result = now
    elif op == "arm":
        _need(args["ticket"] == "89" and args["action"] in ("fs_dm_1", "fs_flurry_1")
              and args["start_ms"] <= now < args["end_ms"])
        result = arm(path, **args)
    else:
        _need(op == "collect")
        sha,scope = args
        with _locked(path) as fd:
            _,raw,_ = _current(fd,sha,scope)
            fields = raw.split(b"|")
            _need(fields[1] == b"89" and fields[6] in (b"fs_dm_1",b"fs_flurry_1") and int(fields[8]) <= now)
        leaves = collect(path,sha,scope)
        _need(leaves["parry"] is None)
        retire(path,sha,scope)
        result = None if leaves["hits"] is None else leaves["hits"].decode("ascii")
    _need(stamp == identity())
    print(json.dumps([stamp,result],ensure_ascii=True,allow_nan=False))
'''


def _program(inputs):
    body = Path(window.__file__).read_text()
    tag = "from jedi_feed501 import NATIVE, _ACTIONS"
    _need(body.count(tag)==1 and body.count("body.isascii()")==1)
    body = body.replace(tag,"NATIVE, _ACTIONS = "+ascii((feed.NATIVE,{"89":"fs_flurry_1|fs_dm_1"})))
    body = body.replace("body.isascii()", "all(x < 128 for x in body)")
    argv = json.dumps(inputs,allow_nan=False)
    return (body+_CHILD+"\nexecute(*json.loads("+ascii(argv)+"))\n").encode()


class _Windows:
    def __init__(self, task, exchange):
        self.exchange = exchange
        self.origin = exchange.binding()
        t, target = self.origin
        _need(t["recipe"] == "jedi89" and t["authorization_sha"] == task["scope"]
              and target["generation"] == task["generation"]
              and all(t[k]==task[k] for k in ("id","tester","attempt","slot","generation","build","setup","expires")))
        self.pin = None

    def _call(self, op, args):
        _need(self.exchange.binding()==self.origin)
        channel = volume220.subprocess
        result = channel.run(list(fresh._COMMAND), input=_program([self.origin[1],self.pin,op,args]),
                             stdout=channel.PIPE, stderr=channel.DEVNULL, timeout=6)
        _need(result.returncode==0 and self.exchange.binding()==self.origin)
        body = fresh.loads(result.stdout.decode("ascii"),max_bytes=65536)
        _need(type(body) is list and len(body)==2)
        stamp, data = body
        _need(type(stamp) is list and len(stamp)==2 and all(type(n) is int and n>=0 for n in stamp)
              and stamp[1] and self.pin in (None,stamp))
        self.pin = stamp
        return data

    def now(self):
        n = self._call("clock",None)
        _need(type(n) is int and abs(n-fresh._ms())<=2500)
        return n

    def arm(self, fields):
        expected = hashlib.sha256(window._permit(**fields)).hexdigest()
        _need(self._call("arm",fields)==expected)
        return expected

    def collect(self, permit, scope):
        body = self._call("collect",[permit,scope])
        _need(body is None or type(body) is str and 0<len(body)<=16384 and body.isascii())
        return body


def _sample(values):
    _need(type(values) is dict and set(values)==_CRIT|_DAMAGE|{"auto_aim"})
    _need(values["auto_aim"] is None or type(values["auto_aim"]) is bool)
    _need(all(v is None or type(v) in (float,int) and math.isfinite(v)
              for k,v in values.items() if k!="auto_aim"))
    low, high = values["lo_exclusive"], values["hi_inclusive"]
    for n in (low,high):
        _need(n is None or type(n) is int and 0<=n<=1000)
    observed = dict(values, effective_chance=None)
    if low is not None and high is not None:
        _need(low<=high)
        observed["effective_chance"] = (high-low)/10
    if all(values[k] is not None for k in ("expertise_sum","multiplier")):
        observed["multiplier_from_sum"] = math.isclose(values["multiplier"],1+values["expertise_sum"]/100,
                                                        rel_tol=1e-6,abs_tol=1e-6)
    return observed


def observation(client, fields, raw):
    """Join the original hit envelope to the stock command and each real roll."""
    _need(fields["ticket"]=="89" and fields["action"] in _STEPS.values()
          and all(client[k]==fields[k] for k in ("scope","actor","weapon","npc","action"))
          and client["actionCrc"]==wire.CRC[client["action"]])
    extras=[]
    plain=None
    if raw is not None:
        _need(type(raw) in (str,bytes) and raw.isascii() and 0<len(raw)<=16384)
        data=json.loads(raw,object_pairs_hook=feed._unique)
        _need(type(data["hits"]) is list)
        for row in data["hits"]:
            _need(type(row) is dict)
            extra=row.pop("qa89",None)
            extras.append(None if extra is None else _sample(extra))
        plain=json.dumps(data,allow_nan=False,separators=(",",":"))
    joined=feed.join(client,ticket="89",build=fields["build"],start_ms=fields["start_ms"],
                     end_ms=fields["end_ms"],hits=plain)
    command=joined["command"]
    rows=joined["hits"] or []
    recorded=[]
    for hit,extra in zip(rows,extras):
        recorded.append({k:hit[k] for k in ("invocation","roll","ms","success","critical","damage","elemental",
                                           "hate_before","hate_after","listed_before","listed_after")})
        recorded[-1]["qa89"]=extra
    expected=3 if command["family"]=="flurry" else 1
    complete=bool(command["sent"] and not command["fault"] and command["ack"] and command["ack"]["result"]==0
        and [h["roll"] for h in rows]==list(range(expected))
        and all(h["relation"]=="same-action" and h["phase"]=="direct" for h in rows))
    measured=bool(complete and any(row["success"] and row["damage"]>0 for row in recorded)
        and all(row["qa89"] is not None and row["qa89"]["auto_aim"] is not None and
                all(row["qa89"][k] is not None for k in (_CRIT|_DAMAGE if row["success"] else _CRIT))
                for row in recorded))
    return dict(command=command,displays=joined["displays"],hits=recorded if raw is not None else None,
                complete=complete, measured=measured)


def compare(windows):
    """Measured carryover, independent of raw damage totals and random critical outcomes."""
    _need([w["step"] for w in windows]==list(_STEPS) and len({w["scope"] for w in windows})==3)
    prior=0
    groups=[]
    for w in windows:
        obs=w["observation"]
        _need(obs["measured"] and obs["command"]["action"]==_STEPS[w["step"]])
        rows=obs["hits"]
        _need(rows[0]["invocation"]>prior)
        prior=rows[0]["invocation"]
        groups.append([hit["qa89"] for hit in rows])
    all_rows=sum(groups,[])
    hits=[[h["qa89"] for h in w["observation"]["hits"] if h["success"]] for w in windows]
    first=groups[0][0]
    comparable=all(r["auto_aim"]==first["auto_aim"] and r["critical_decrease"]==0 for r in all_rows)
    unclipped=all(math.isclose(r["effective_chance"], max(0,math.floor(10*r["critical_chance"]+.5))/10,
                             abs_tol=1e-5) and r["critical_chance"]>=0 for r in all_rows)
    critical=[r["critical_chance"]-original["critical_chance"] for original,r in zip(groups[0],groups[2])]
    return dict(same_controls=comparable,unclipped=unclipped,
                damage_lines=[[r["damage_line"] for r in group] for group in hits],
                critical_lines=[[r["critical_line"] for r in group] for group in groups],
                critical_delta=critical,
                single_application=all(r["damage_line"]==(2 if i else 0) and
                    r.get("multiplier_from_sum") is True and r["expertise_sum"]==r["damage_line"]
                    for i,group in enumerate(hits) for r in group),
                critical_once=all(r["critical_line"]==(1 if i else 0)
                    for i,group in enumerate(groups) for r in group) and
                    all(math.isclose(change,1,abs_tol=1e-5) for change in critical))

def run(task, peer, exchange, record):
    """One observed fresh session. Exit and any open custody remain with the caller."""
    _task(task)
    out=dict(mode="jedi89",measured=False,windows=[],issue=None,threat_measured=False)
    stage="setup"
    seq=0

    def guard():
        peer.window.guard()
        _need(peer.matched_clocks==2 and peer.quiet() and time.time()<task["expires"]
              and fresh._ms()<exchange._end)

    def send(prefix,data):
        guard()
        peer.send(prefix+json.dumps(data,separators=(",",":"),allow_nan=False))

    def receive(event):
        row=peer.receive(event,5)
        _need(row.pop("event")==event)
        guard()
        return row

    def step(op,**kwargs):
        send("next ",dict(op=op,**kwargs))
        return receive("step")

    def wait(op,key,seconds,**kwargs):
        limit=time.monotonic()+seconds
        while True:
            row=step(op,**kwargs)
            if op=="status":
                _need(set(row)==wire.STATUS and all(type(v) is bool or v is None and k in ("ordinary","learned")
                      for k,v in row.items()) and row["unexpired"] is True)
            _need(row.get("stopped",False) is False and row.get("ordinary") is not False)
            if row[key] is True:
                if op=="status":
                    _need(all(row[k] is True for k in wire.STATUS-{"stopped"}))
                elif op in ("ready501","clear501"):
                    _need(row["ordinary"] is True)
                return
            _need(time.monotonic()<limit)
            time.sleep(.2)

    def command(label,r):
        nonlocal stage,seq
        action=_STEPS[label]
        scope=_scope(task,label)
        stage=label+"-eligible"
        wait("status","eligible",10)
        stage=label+"-gate"
        gate=step_gate()
        expected=dict(scope=scope,action=action,actor=r["actor"],weapon=r["weapon"],npc=r["npc"],
                      actionCrc=wire.CRC[action])
        _need(set(gate)==set(expected)|{"sequence"} and all(gate[k]==v for k,v in expected.items())
              and type(gate["sequence"]) is int and max(seq,0x40000000)<gate["sequence"]<0x80000000)
        seq=gate["sequence"]
        start=io.now()
        end=start+16000
        _need(end+2500<exchange._end and (not out["windows"] or start>=out["windows"][-1]["end_ms"]))
        fields=dict(ticket="89",scope=scope,actor=r["actor"],npc=r["npc"],weapon=r["weapon"],
                    action=action,start_ms=start,end_ms=end,build=task["build"])
        w=dict(step=label,scope=scope,action=action,start_ms=start,end_ms=end,
               setup_sight=label!="flurry",effective_visibility=None,
               vector=[r[k] for k in ("damage","sweep","critical")],sequence=seq,
               attempted=False,sent=False,retired=False)
        out["windows"].append(w)
        stage=label+"-record"
        w["decision"]=record(label,dict(gate=fingerprint(gate),window=fingerprint(fields),
                                        receipt=exchange.setup_sha if label=="base" else exchange.bonus_sha,
                                        scope=scope,sequence=seq,action=action))
        _need(fresh._hex(w["decision"]))
        stage=label+"-arm"
        permit=io.arm(fields)
        w["permit"]=permit
        snapshot=None
        try:
            stage=label+"-send"
            flags={k:r[k] for k in wire.FLAGS}
            if label=="flurry":
                # C773SIGHT. No second bidirectional sight query is claimed.
                flags["lineOfSight"]=None
            reply=wire._reply(gate,flags)
            guard()
            _need(0<=time.monotonic()-sent_at<8 and fresh._ms()+2500<end)
            w.update(attempted=True,sent=None)
            send("jedi-yes ",reply)
            response=receive("step")
            if response=={"sent":False,"sequence":None} and response["sent"] is False:
                w.update(sent=False)
            _need(response.get("sent") is True and response["sequence"]==seq)
            w.update(sent=True)
            stage=label+"-client"
            snapshot=wire._snapshot(step,gate,None)
        finally:
            # Retire this exact scope only, even on a rejected send, using
            # the original isolated observer clock and no new game request.
            limit=time.monotonic()+21
            while True:
                remaining=(end-io.now())/1000
                if remaining<=0:
                    break
                _need(time.monotonic()<limit)
                time.sleep(min(remaining,1))
            raw=io.collect(permit,scope)
            w["retired"]=True
            w["receipt"]=None if raw is None else hashlib.sha256(raw.encode("ascii")).hexdigest()
        stage=label+"-join"
        snapshot=wire._snapshot(step,gate,snapshot)
        w["observation"]=observation(snapshot,fields,raw)
        if w["observation"]["complete"] and any(h["success"] and h["damage"]>0 for h in w["observation"]["hits"]):
            w["effective_visibility"]=True
        stage=label+"-incomplete"
        _need(w["observation"]["complete"])
        if label!="flurry":
            _need(w["effective_visibility"] is True)
        return w

    def step_gate():
        nonlocal sent_at
        send("next ",dict(op="attack"))
        sent_at=time.monotonic()
        return receive("jedi_gate")

    sent_at=None
    try:
        guard()
        initial=_setup(task,exchange.setup())
        out.update(setup_sha=exchange.setup_sha,encounter=fingerprint(
            [task["attempt"],initial["actor"],initial["weapon"],initial["npc"]]),
            level=initial["level"],distance=initial["distance"],mitigation=initial["mitigation"])
        _need(fresh._hex(exchange.setup_sha))
        io=_Windows(task,exchange)
        stage="ordinary-ready"
        wait("ready501","ready",12)
        stage="target"
        site=dict(x=initial["site664"][1], z=initial["site664"][2],
                  actorHealth=initial["actorHealth"],npcHealth=initial["npcHealth"])
        _need(step("target501",npc=initial["npc"],weapon=initial["weapon"],site=site).get("bound") is True)
        base=command("base",initial)
        stage="base-clear"
        wait("clear501","clear",55)
        stage="bonus"
        guard()
        approval=record("bonus",dict(base=fingerprint(base),scope=base["scope"],receipt=base["receipt"]))
        _need(fresh._hex(approval))
        bonus=_setup(task,exchange.bonus(approval),initial)
        _need(fresh._hex(exchange.bonus_sha))
        out["bonus_sha"]=exchange.bonus_sha
        for label in ("strike","flurry"):
            stage=label+"-readiness"
            scope=_scope(task,label)
            if label=="flurry":
                wait("clear501","clear",55)
                stage="post-strike-readiness"
                # Both scopes have ended. Final Flurry must be clear of its
                # 12s cooldown measured from its actual prior invocation.
                latest=max(h["ms"] for h in base["observation"]["hits"])
                _need(io.now()>=latest+12000 and exchange.binding()==io.origin)
            wait("pair501","pair",8,scope=scope)
            _need(step("compare501",scope=scope).get("bound") is True)
            command(label,bonus)
        stage="measurement"
        out["comparison"]=compare(out["windows"])
        out["measured"]=out["comparison"]["same_controls"] and out["comparison"]["unclipped"]
        if not out["measured"]:
            out["issue"]="controls-or-clipping"
    except Exception:
        out["issue"]=stage
    return out
