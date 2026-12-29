"""One destination-local survey, same peer. No ticket command or retry."""
import json,time,math
import fresh_exchange as x
from handoff import require,digest
from math import isfinite

def check_transfer(files,permit,home,back=False):
    """Check immutable transport evidence on landing or after the last read.
    Exact journal membership and safe leaf reads are the caller's responsibility.
    """
    p=permit.split("|")
    require(len(p)==12 and p[:3]==["A766","W8","endor1202"]
            and 0<=int(p[9])-int(p[8])<=120000 and 0<int(p[10])-int(p[9])<=600000)
    out=files["endor.out"]
    origin=out.split("|")
    require(len(origin)==5 and origin[4]==digest(permit) and
            all(isfinite(float(x)) for x in origin[:4]) and float(origin[3])>0
            and list(map(float,origin[:3]))==list(home))
    def receipt(request,name,marker):
        raw=files["endor."+name]
        values=raw.split("|")
        require(len(values)==5 and values[0]==digest(request) and
                files["endor."+marker]==digest(raw) and
                int(p[9])<=int(values[4])<int(p[10]) and all(isfinite(float(x)) for x in values[1:4]))
        return values[1:4]
    a=receipt(out,"in","land")
    require(float(a[0])==-1108 and float(a[2])==1624 and float(a[1])!=0)
    if back:
        arm="|".join(["A766",digest(permit),p[7],digest(files["read.49.json"]),"50"])
        require(files["read.50.used"]==files["read.50.arm"]==arm)
        req="|".join(map(digest,(out,files["endor.land"],files["read.49.json"],arm)))
        require(files["endor.back"]==req and receipt(req,"home","end")==origin[:3])


def channel1438(inner,stamp,identity,op,permit,proof,prior,arm,serial,last,read,incoming,publish):
    import os,json
    names={"creation.proof","request.permit"}
    if op=="begin":return [stamp,None,False]
    def transfer(back):
        return {"endor."+k for k in (("back","home","end") if back else ("out","in","land"))}
    def seen():return set(os.listdir(inner))
    def check(back,row):
        keys=transfer(False)
        if back:keys|=transfer(True)|{"read.49.json","read.50.used","read.50.arm"}
        check_transfer({k:read(k) for k in keys},permit,row["home_xyz"],back)
    if serial:
        require(type(last)==list and len(last)==serial-1 and read("setup.json")==prior and read("setup.used")==permit)
        names|=transfer(False)|{"setup.used","setup.json"}
        check(False,json.loads(prior))
        previous=digest(prior)
        for i in range(1,serial+1):
            command="|".join(["A766",digest(permit),permit.split("|")[7],previous,str(i)])
            if i==serial:require(command==arm);break
            base="read.%s."%i
            require(read(base+"arm")==read(base+"used")==command and digest(read(base+"json"))==last[i-1])
            previous=last[i-1]
            names.update(base+s for s in ("arm","used","json"))
        base="read.%s."%serial
        leaf=base+"arm"
        if op=="arm":
            require(identity()==stamp and seen()==names)
            publish(leaf,arm)
            return [stamp,None,False]
        names.add(leaf)
        require(read(leaf)==arm)
    else:base="setup."
    used,result=base+"used",base+"json"
    extra=transfer(serial==50) if serial in (0,50) else set()
    actual=seen()
    require(names<=actual<=names|{used,result}|extra)
    consumed=used in actual
    if consumed:require(incoming(used,arm or permit)==(arm or permit))
    raw=incoming(result) if result in actual else None
    if raw is not None:
        require(consumed and read(result)==raw and len(raw)<=4096 and identity()==stamp)
        row=json.loads(raw)
        if row["status"]=="ready":
            require(seen()==names|extra|{used,result})
            if extra:check(serial==50,row)
    return [stamp,raw,consumed]

PUBLIC={"ordinary-"+v for v in "attached authority busy combat condition conflict immunity inactive posture privilege state world".split()}
PUBLIC.update("endor-"+v for v in ("admission arm body circle drift event footing ground height initial length link "
              "local order origin overlap parent phase pin planet point pose query radius receipt return role scene "
              "scope sight slope solid stale time track traffic transfer unknown used world").split())
PUBLIC.update("endor-"+stage+"-"+reason
              for stage in "origin preflight recheck landing first-preview arrived preview return home-check return-check home".split()
              for reason in "world ground footing solid scope length height slope query traffic local parent radius overlap sight unknown".split())

class Exchange(x.Exchange):
    def __init__(self,ticket,profile,birth,guard):
        require((ticket["id"],ticket["tester"],ticket["recipe"])==("Controller-P16-1202","W8","endor1202"))
        super().__init__(ticket,profile,birth,guard.poll1302)
    def frame(self,n,arm):
        with self._lock:
            require(self._phase==("setup" if n==0 else "walk") and 0<=n<=50)
            self._phase=None
            phase="approach" if n else "setup"
            if n:
                require(n==self._serial+1 and arm=="|".join(("A766",self.request_sha,self._nonce,
                        self._last[-1] if self._last else self.setup_sha,str(n))))
                self._serial=n
                self._arm=arm
                require(self._call("arm",phase)==(None,False))
            while True:
                raw,done=self._call("poll",phase)
                if raw is not None:break
                time.sleep(.18)
            row=x.loads(raw,max_bytes=4096)
            require(done and row["request_sha"]==self.request_sha and row["nonce"]==self._nonce
              and row["actor"]==self._actor and all(row[k]==self._ticket[k] for k in ("generation","recipe","attempt"))
              and self._start<=row["observed_ms"]<=x._ms()<self._end and row["status"] in ("ready","hold"))
            if not n:self._prior,self._last,self.setup_sha=raw,[],digest(raw)
            else:self._last.append(digest(raw))
            if row["status"]=="hold":
                reason=row.get("reason")
                clean=(set(row)==x._ENVELOPE|{"reason"} and type(reason) is str and reason in PUBLIC)
                self.hold="endor-hold-"+(reason if clean else "unknown")
                return None
            require(type(row["index"]) is int and row["index"]==n)
            self.hold=None
            self._phase="walk" if n<50 else None
            return raw

def complete(out):
    # No geometry sample can certify unobserved room, landing sites or foliage.
    if not isinstance(out,dict) or out.get("issue") is not None:return False
    r=out.get("report")
    if not isinstance(r,dict) or r.get("held") is not None or r.get("home") is not True:return False
    points=r.get("points")
    def valid(p):
        return type(p) is list and len(p)==3 and all(type(v) in (int,float) and math.isfinite(v) for v in p)
    if not x._hex(r.get("build")) or not x._hex(r.get("generation")) or out.get("index")!=50:return False
    frames=out.get("frames")
    if type(frames) is not list or len(frames)!=50 or r.get("build")!=out.get("build"):return False
    for n,frame in enumerate(frames):
        if (type(frame) is not dict or frame.get("index")!=n or not valid(frame.get("local"))
            or not valid(frame.get("world")) or math.dist(frame["local"],frame["world"])>.12
            or frame.get("city") is not True or type(frame.get("observed_ms")) is not int
            or n and frame["observed_ms"]<=frames[n-1]["observed_ms"]):return False
        u=min(n,36)/36 if n<=37 else min(n-37,11)/11
        tx,tz=(-1108+48*u,1624) if n<=37 else (-1060+8*u,1624-12*u)
        a,y,b=frame["local"]
        if math.hypot(a-tx,b-tz)>.1201 or n and math.dist(frame["local"],frames[n-1]["local"])>1.5:return False
        for a,y,b in (frame["local"],frame["world"]):
            if not (-2048<=a<0 and 0<=b<2048 and y!=0 and math.hypot(a+898,b-1587)<=400):return False
    if out.get("defense")!=dict(body=r.get("body"),back_sight=r.get("backSight")) or out.get("landmarks")!=dict(
            controller=r.get("controller"),port=r.get("port")):return False
    return (set(("room","foliage","landings","held"))<=set(r) and r.get("pedestrianOnly") is True and r.get("placementApproved") is False
         and r.get("room") is r.get("foliage") is r.get("landings") is None
         and type(points) is list and len(points)==3 and
         all(type(p) is dict and p.get("point")==label and valid(p.get("xyz")) and p["xyz"][1]!=0
             and math.hypot(p["xyz"][0]-a,p["xyz"][2]-b)<=.12 and p.get("city") is True
             for p,(label,a,b) in zip(points,(("A",-1108,1624),("D",-1060,1624),("O",-1052,1612))))
         and all(p["xyz"]==frames[i]["local"] for i,p in zip((0,37,49),points))
         and r.get("backSight") is True and type(r.get("body")) in (int,float) and .6<=r["body"]<math.inf
         and all(type(r.get(k)) is dict and r[k].get("source")==key and valid(r[k].get("xyz"))
                 and all(r[k].get(v) is True for v in ("exterior","city","circle"))
                 for k,key in (("controller",-940748906),("port",6705352)))
         and type(out.get("receipts")) is list and len(out["receipts"])==51 and all(x._hex(p) for p in out["receipts"]) and len(set(out["receipts"]))==51)

def run(task,peer,exchange,record):
    arm=None
    out=dict(issue="endor-unverified",receipts=[],frames=[],build=task["build"])
    for n in range(51):
        out["index"]=n
        raw=exchange.frame(n,arm)
        if raw is None:
            out.update(issue=exchange.hold,stage="setup" if n==0 else "read."+str(n),
                       hold_sha=exchange._last[-1] if n else exchange.setup_sha)
            return out
        out["receipts"].append(digest(raw))
        data=x.loads(raw,max_bytes=4096)
        if n<50:
            out["frames"].append({k:data[k] for k in ("index","observed_ms","local","world","city")})
            if n==37:out["defense"]={k:data[k] for k in ("body","back_sight")}
            if n==49:out["landmarks"]={k:data[k] for k in ("controller","port")}
        packet=dict(op="frame",raw=raw,used=arm,n=n,start=exchange._start,end=exchange._end)
        peer.send("next "+json.dumps(packet,separators=(",",":")))
        reply=peer.receive("step",25)
        require(reply.pop("event")=="step")
        if "report" in reply:
            r=reply["report"]
            require(r["build"]==task["build"] and r["generation"]==task["generation"])
            if n==50 and r["home"] and r["held"] is None:
                out["anchorComparison"]={}
                for key,ref in (("controller",[-977,73,1554]),("port",[-977.59,73,1554.06])):
                    obj=r[key]
                    out["anchorComparison"][key]=None if obj is None else dict(
                        reference=ref,delta=[a-b for a,b in zip(obj["xyz"],ref)],distance=math.dist(obj["xyz"],ref))
            out.update(report=r,issue=None if n==50 and r["home"] and r["held"] is None else "endor-incomplete")
            if out["issue"] is None and not complete(out):out["issue"]="endor-partial"
            return out
        require(n<50 and set(reply)=={"n","arm"} and reply["n"]==n+1)
        arm=reply["arm"]
    return out
