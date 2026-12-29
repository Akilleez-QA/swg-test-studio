"""Dormant Swift Heal QA observations. No commands, timers or random calls."""
from math import isfinite
NAMES = tuple(f"me_bacta_{f}_{r}" for f,n in (("ampule",6),("grenade",5)) for r in range(1,n+1))
def timing(first, reuse):
    """Two authenticated per-sequence traces. Each timestamp is server Clock seconds."""
    def valid(v):
        return type(v) in (int,float) and isfinite(v) and v>=0
    for row in (first,reuse):
        if (row["complete"] is not True or row["command"] not in NAMES or not row["authority"] or not row["actor"]
            or not row["target"] or row["target"]==row["actor"] or row["actual"]!=row["target"]
            or type(row["sequence"]) is not int or not 0<row["sequence"]<=0xffffffff
            or row["authorityVerified"] is not True or row["action"] is not True):
            raise ValueError("unmatched execution")
        times=[row[k] for k in ("enqueue","execute","success")]
        if not all(map(valid,times)) or times!=sorted(times):
            raise ValueError("missing execution or successful return")
    if (any(first[k]!=reuse[k] for k in ("actor","authority","target","command","attempt","lifetime"))
        or not first["attempt"] or not first["lifetime"] or first["sequence"]==reuse["sequence"]):
        raise ValueError("different scope or repeated sequence")
    if not all(valid(first[k]) for k in ("frame","end","commit","ready","commitFrame")) or (
        first["ready2"] is None and first["secondaryGroup"] != 0xffffffff or
        first["ready2"] is not None and not valid(first["ready2"])):
        raise ValueError("missing timer evidence")
    if not (first["frame"]<=first["execute"]<=first["success"]<=first["commit"]<=reuse["execute"]
            and first["frame"]<=first["end"]<=first["commitFrame"]<=first["commit"]):
        raise ValueError("execution order")
    bonus,roll=first["bonus"],first["roll"]
    if (type(bonus) is not int or bonus<=0 or type(roll) is not int or not 1<=roll<=99
        or type(first["reset"]) is not bool or first["complete"] is not True):
        raise ValueError("proc evidence incomplete")
    return dict(proc=first["reset"],rollQualified=roll+bonus>99,bonus=bonus,roll=roll,
                execution=first["end"]-first["frame"],actualReuse= reuse["execute"]-first["execute"],
                committedWait=first["ready"]-first["commitFrame"],
                committedWait2=None if first["ready2"] is None else first["ready2"]-first["commitFrame"],
                afterExecution=reuse["execute"]-first["end"],
                queueWait=reuse["execute"]-reuse["enqueue"])
