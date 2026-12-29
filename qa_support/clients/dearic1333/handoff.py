"""Offline companion and verified signed-host input checks. No entry points."""
from hashlib import sha256
from math import isfinite
from json import loads

PAIR = "6b40bb9aa4d65ffd2fc0a16ccc830f6727080666f45b727373815e5863cc9423"
CASES = {"Controller-P16-1194": ("W3","dearic1194"),
         "Controller-P14-769": ("W7","market769"),
         "Controller-P13-219": ("W8","chronicles219")}

def require(value):
    if not value:
        raise ValueError("Preserve the existing scene, actor and receipts")

def pair(raw, source, target, *, inverse=False):
    require(type(inverse) is bool and sha256(raw).hexdigest()==PAIR)
    data=loads(raw)
    before,after=data["inverse"],data["forward"]
    require((source,target)==((after,before) if inverse else (before,after)))

def vendor(root,state,prior):
    """Called inside the accepted M29 signed reader before carrying this row."""
    from swg_test_studio.pull_board import fingerprint as pin,verify
    from swg_test_studio.store import read_json
    from intake1176 import outcome
    key="Controller-P13-219"
    j=state["fresh766"][key]
    require(j["id"]==key and (j["tester"],j["recipe"])==CASES[key] and j["version"]==39
            and j.get("phase1310") is True and j["status"]=="submitted" and j["stage"]=="retired"
            and j["generation"]==state["realm"]["generation"]==prior.M29
            and j["driver_active"] is j["action"] is False and not j.get("pending")
            and not j.get("peer_uncertain") and not j.get("facts1176") and j["events"]==[]
            and j["birth"]==state["fresh_actors"][j["attempt"]]
            and j["authorization_sha"]==prior.q._authorize(state,j)
            and j["review"]["reviewer"]=="W1" and j["outcome"]==j["review"]["outcome"]=="partial"
            and j["exit"]==dict(world_entered=True,ordinary_logout=True,frame="loggedOut",process_ended=True))
    prior.first(root,state,j)
    ref=verify(root,j["report"],{"evidence"})
    require(ref["path"]=="evidence/"+j["attempt"]+"/fresh.json")
    row=read_json(root/ref["path"])
    require(pin(row)==j["review"]["expected"]==j["expected"] and row["attempt"]==j["attempt"]
            and row["result"]["measured"] is False
            and row["result"]["issue"]==j["issue"]=="setup-hold-chronicles-site-sight")
    outcome(j,row,"partial")
    return pin(j)

def digest(value):
    return sha256(value.encode("ascii")).hexdigest()

def check_transfer(files,permit,home,back=False):
    """Check immutable transport evidence on landing or after the last read.
    Exact journal membership and safe leaf reads are the caller's responsibility.
    """
    p=permit.split("|")
    require(len(p)==12 and p[:3]==["A766","W3","dearic1194"]
            and 0<=int(p[9])-int(p[8])<=120000 and 0<int(p[10])-int(p[9])<=600000)
    out=files["dearic.out"]
    origin=out.split("|")
    require(len(origin)==5 and origin[4]==digest(permit) and
            all(isfinite(float(x)) for x in origin[:4]) and float(origin[3])>0
            and list(map(float,origin[:3]))==list(home))
    def receipt(request,name,marker):
        raw=files["dearic."+name]
        values=raw.split("|")
        require(len(values)==5 and values[0]==digest(request) and
                files["dearic."+marker]==digest(raw) and
                int(p[9])<=int(values[4])<int(p[10]) and all(isfinite(float(x)) for x in values[1:4]))
        return values[1:4]
    a=receipt(out,"in","land")
    require(float(a[0])==44 and float(a[2])==-3002 and float(a[1])!=0)
    if back:
        arm="|".join(["A766",digest(permit),p[7],digest(files["read.106.json"]),"107"])
        require(files["read.107.used"]==files["read.107.arm"]==arm)
        req="|".join(map(digest,(out,files["dearic.land"],files["read.106.json"],arm)))
        require(files["dearic.back"]==req and receipt(req,"home","end")==origin[:3])
