"""SWG-89/90. Join one authenticated command window without guessing a roll.

The caller authenticates the two independent receipts and the per-command
scope. Actor, defender and weapon IDs are compared privately. CM279 is a
command receipt. CM204 can aggregate rolls and has no cross-source roll key.
Neither supplies an absent server critical, action result or threat delta.
"""
import math
import re


def _need(ok):
    if not ok:
        raise ValueError("Conflicting Jedi observation")


def _uint(n, maximum=(1 << 63)-1):
    _need(n is None or type(n) is int and 0 <= n <= maximum)
    return n


def _number(n):
    _need(n is None or type(n) in (int,float) and math.isfinite(n))
    return n


def _flag(value):
    _need(value is None or type(value) is bool)
    return value


def _action(value):
    _need(value is None or type(value) is str and re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,95}",value))
    return value


def _family(action):
    for pattern,kind in ((r"fs_flurry_([1-7])","flurry"),(r"fs_dm_([1-7])","strike"),
                         (r"fs_dm_cc_crit_([1-5])","shockwave")):
        match=re.fullmatch(pattern,action or "")
        if match:
            return kind,int(match[1])
    if action in ("fs_saber_reflect_buff","fs_saber_reflect"):
        return ("reflect-activation" if action.endswith("_buff") else "reflect-hit"),None
    return None,None


def _client(c):
    action=_action(c.get("action"))
    seq=_uint(c.get("sequence"),0xffffffff)
    crc=_uint(c.get("actionCrc"),0xffffffff)
    sent=_flag(c.get("sent"))
    fault=c.get("fault")
    _need(fault is None or type(fault) is str)
    family,rank=_family(action)
    command=dict(action=action,family=family,rank=rank,sequence=seq,action_crc=crc,
                 sent=sent,fault=fault is not None,ack=None)
    ack=c.get("ack")
    if ack is not None:
        _need(type(ack) is dict and ack.get("kind")=="command" and ack.get("actor")==c["actor"]
              and sent is True and seq and _uint(ack.get("sequence"))==seq)
        detail=ack.get("detail")
        _need(detail is None or type(detail) is int and -(1<<31)<=detail<(1<<31))
        command["ack"]=dict(sequence=seq,result=_uint(ack.get("result"),8),
                            wait=_number(ack.get("wait")),detail=detail)
    displays=[]
    _need(type(c.get("displays",[])) is list)
    for row in c.get("displays",[]):
        _need(type(row) is dict and row.get("kind")=="combat" and row.get("actor")==c["actor"])
        pair=row.get("attacker"),row.get("defender")
        own=pair==(c["actor"],c["npc"])
        _need((own and row.get("weapon")==c["weapon"]) or pair==(c["npc"],c["actor"]))
        shown=_uint(row.get("actionCrc"),0xffffffff)
        displays.append(dict(direction="outgoing" if own else "incoming",
            action_id=_uint(row.get("actionId"),0xffffffff),action_crc=shown,
            requested_crc=shown==crc if own and shown is not None and crc is not None else None,
            defense=_uint(row.get("defense"),9),damage=_uint(row.get("damage"),65535)))
    return command,displays


def _hit(row,command):
    _need(type(row) is dict)
    action=_action(row.get("action"))
    family,rank=_family(action)
    direction,phase=row.get("direction"),row.get("phase")
    _need(direction in (None,"outgoing","incoming","unknown") and
          phase in (None,"direct","delayed","activation","parry","queued","unknown"))
    hit=dict(action=action,family=family,rank=rank,direction=direction,phase=phase,
             sequence=_uint(row.get("sequence"),0xffffffff),control=row.get("control"))
    _need(hit["control"] in (None,"strike","ordinary"))
    for key in ("invocation","roll","ms","exacting_points"):
        hit[key]=_uint(row.get(key))
    for key in ("success","critical","listed_before","listed_after","isolated",
                "tethered","eligible_miss","proc_suppressed"):
        hit[key]=_flag(row.get(key))
    for key in ("damage","elemental","hate_before","hate_after","crit_chance",
                "strike_damage","strike_critical","action_cost","cooldown"):
        hit[key]=_number(row.get(key))
    before,after=hit["hate_before"],hit["hate_after"]
    hit["hate_delta"]=_number(after-before) if None not in (before,after) else None
    # A matching command sequence is stronger than sharing the same window.
    # The defender's own action is never the player's command.
    if direction=="outgoing" and hit["sequence"] is not None:
        _need(hit["sequence"]>0 and hit["sequence"]==command["sequence"])
    direct=action==command["action"] and action is not None
    returned=command["family"]=="reflect-activation" and family=="reflect-hit" and phase=="queued"
    hit["relation"]=("incoming" if direction=="incoming" else
                     "unknown" if direction!="outgoing" else
                     "queued-reflect" if returned else
                     "same-action" if direct else "unmatched")
    # Keep counts and measurements separate from the expected multiplier.
    # Activation, other attacks, possible overlap and tethering are excluded.
    hit["threat_sample"]=None
    if (command["sent"] is True and not command["fault"] and command["ack"] and
            command["ack"]["result"]==0 and direction=="outgoing" and
            hit["invocation"] is not None and hit["roll"] is not None and
            hit["isolated"] is True and hit["tethered"] is False and hit["hate_delta"] is not None):
        mode=None
        if direct and family=="shockwave" and phase=="delayed":
            mode="shockwave"
        elif returned:
            mode="queued-reflect"
        elif direct and phase=="direct" and hit["control"]=="ordinary":
            mode="ordinary-control"
        if mode and hit["success"] is True and hit["damage"] is not None:
            hit["threat_sample"]=mode
        elif mode and hit["success"] is False and hit["eligible_miss"] is True:
            hit["threat_sample"]="eligible-miss"
    return hit


def join(client,server=None):
    """Return redacted observations in each source's own order, never a verdict.

    An absent independent receipt leaves hits unknown. An explicitly empty
    receipt means zero reported rows, without asserting zero attacks. Neither
    the Flurry rank nor the table's usual roll count creates evidence.
    """
    _need(type(client) is dict and type(client.get("scope")) is str and
          re.fullmatch("[0-9a-f]{64}",client["scope"]))
    ids=[client.get(k) for k in ("actor","npc","weapon")]
    _need(all(type(v) is str and re.fullmatch("[1-9][0-9]{0,18}",v) and int(v)<1<<63
              for v in ids) and len(set(ids))==3)
    command,displays=_client(client)
    result=dict(scope=client["scope"],command=command,displays=displays,hits=None)
    if server is None:
        return result
    _need(type(server) is dict and all(server.get(k)==client[k] for k in ("scope","actor","npc","weapon")))
    rows=server.get("hits")
    if rows is None:
        return result
    _need(type(rows) is list)
    seen=set()
    result["hits"]=[]
    for row in rows:
        hit=_hit(row,command)
        key=hit["invocation"],hit["roll"]
        if None not in key:
            _need(key not in seen)
            seen.add(key)
        result["hits"].append(hit)
    return result
