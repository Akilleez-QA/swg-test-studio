"""Pure Python 3.6 source for injection into the fixed C838 exchange child."""


def chain838(names, phase, serial, permit, arm, prior, last, read, incoming):
    """Recognize exactly the local prefix. Caller still checks all outer names.

    The caller pins the returned digest vector at every poll and compares the
    two vectors before accepting each window. No path or operation comes from
    a receipt. The locked reader resolves only the constants below.
    """
    import hashlib
    import json
    import math
    import re

    def need(ok):
        if not ok:
            raise ValueError("Unverified Burst journal")

    def sha(*args):
        return hashlib.sha256("|".join(map(str, args)).encode("ascii")).hexdigest()

    def digest(s):
        return type(s) is str and re.fullmatch("[0-9a-f]{64}",s) and int(s,16) != 0

    def unique(fields):
        row = dict(fields)
        need(len(row)==len(fields))
        return row

    def parse(raw):
        need(type(raw) is str and 0<len(raw)<=2048 and raw.startswith("{") and raw.endswith("}")
             and "\n" not in raw and "\r" not in raw)
        return json.loads(raw,object_pairs_hook=unique)

    def number(n):
        return type(n) in (float,int) and math.isfinite(n)

    def pose(xyz,z):
        need(type(xyz) is list and len(xyz)==3 and all(map(number,xyz))
             and math.hypot(xyz[0]-2484,xyz[2]-z)<=.25)

    steps = ("level place-medic place-ally check-in injure-medic-in injure-ally-in ready-in "
             "move-ally check-out injure-medic-out injure-ally-out ready-out").split()
    base = set("index prior arm_sha actor observed_ms step pair intent".split())
    stats = set("command rank radius max_range distance medic_health medic_max ally_health ally_max "
                "action medic_health_regen ally_health_regen".split())
    need(type(last) is dict and set(last)=={"actors","permits","pins"} and
         type(serial) is int and serial in (0,1) and phase in
         ("inside","goin","endin","outside","goout","endout") and
         (not serial or phase not in ("goin","goout")))
    actors, permits, pinned = last["actors"],last["permits"],last["pins"]
    need(all(type(rows) is list and len(rows)==2 and rows[0]!=rows[1] for rows in (actors,permits))
         and all(type(a) is str and re.fullmatch("[1-9][0-9]{0,18}",a) and 1<int(a)<2**63 for a in actors)
         and all(map(digest,permits)) and type(pinned) is list and len(pinned)<=24 and all(map(digest,pinned)))
    p = permit.split("|")
    need(len(p)==12 and p[:4]==["A766","W2","burst400",actors[serial]] and sha(permit)==permits[serial])
    later = phase in ("outside","goout","endout")
    pair = parent = sha("B825",permits[0],permits[1],2484,4775)
    when = int(p[9])
    end = int(p[10])
    maximum = 24 if later else 14
    leaves = ["step%d.%s"%(i,ext) for i in range(12) for ext in ("used","json")]
    found = {s for s in names if s.startswith("step")}
    n = len(found)
    need(len(pinned)<=n<=maximum and found==set(leaves[:n]))
    if later:
        need(len(pinned)>=14)
    if phase in ("inside","outside"):
        first = 14 if later else 0
        if phase+".arm" not in names or phase+".used" not in names:
            need(n==first)
        if phase+".json" in names or ("goout.json" if later else "goin.json") in names:
            need(n==maximum)
    else:
        need(n==maximum and len(pinned)==maximum)
    pins = []
    for window,lo,hi in (("inside",0,7),("outside",7,12)):
        if lo and not later:
            break
        literal = arm if phase==window else prior[window+".arm"]
        fields = literal.split("|")
        need(len(fields)==8 and fields[:4]==["B838",permits[0],permits[1],window]
             and all(digest(fields[i]) for i in (4,5,7))
             and fields[4+serial]==sha(prior["endin.json" if lo else "setup.json"])
             and re.fullmatch("[1-9][0-9]{0,9}",fields[6]) and int(fields[6])<=4294967295)
        expired = sha("E838",fields[4],fields[5]) if lo else "-"
        seal = sha(literal)
        for i in range(lo,hi):
            if len(pins)==n:
                break
            target = actors[int(i in (2,5,7,10))]
            intent = sha(pair,i,steps[i],parent,expired)
            used = seal+"|"+intent
            leaf = leaves[2*i]
            need(incoming(leaf,used)==used)
            pins.append(sha(used))
            if len(pins)==n:
                break
            raw = incoming(leaves[2*i+1])
            row = parse(raw)
            extra = {"arrival"} if i in (1,2,7) else stats if i in (6,11) else set()
            need(set(row)==base|extra and type(row["index"]) is int and row["index"]==i
                 and row["prior"]==parent and row["actor"]==target and row["step"]==steps[i]
                 and row["pair"]==pair and row["intent"]==intent and row["arm_sha"]==seal
                 and type(row["observed_ms"]) is int and when<=row["observed_ms"]<end)
            when = row["observed_ms"]
            if i in (1,2,7):
                pose(row["arrival"],{1:4775,2:4785,7:4795}[i])
            if i in (6,11):
                d = row["distance"]
                need(row["command"]=="me_hot_ae_1" and number(d) and
                     (15<d<48 if lo else 0<d<15) and
                     all(type(row[k]) is int for k in stats-{"command","distance","medic_health_regen","ally_health_regen"})
                     and row["rank"]==1 and row["radius"]==15 and row["max_range"]==48 and row["action"]>=675)
                for role in ("medic","ally"):
                    rate = row[role+"_health_regen"]
                    need(number(rate) and rate==0 and row[role+"_max"]-720==row[role+"_health"]>0)
                receipt = window+".json"
                if receipt in names:
                    r = parse(incoming(receipt))
                    need(r["status"]=="ready" and r["medic"]==actors[0] and r["ally"]==actors[1]
                         and r["sequence"]==int(fields[6]) and r["peer_sha"]==fields[7]
                         and r["ended"]==expired and type(r["observed_ms"]) is int
                         and when<=r["observed_ms"]<end and
                         all(r[k]==row[k] for k in stats|{"step","pair","prior","intent","arm_sha"}))
                    pose(r["medic_xyz"],4775)
                    pose(r["ally_xyz"],4795 if lo else 4785)
                    when = r["observed_ms"]
            parent = sha(raw)
            pins.append(parent)
    need(len(pins)==n and pins[:len(pinned)]==pinned)
    # Pin the checked bytes across the scan, including a lone pending .used.
    need(all(sha(read(leaves[i]))==value for i,value in enumerate(pins)))
    return found,pins
