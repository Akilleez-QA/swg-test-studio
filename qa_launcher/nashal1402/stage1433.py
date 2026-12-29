"""Nashal hold reduction for a signed supervisor. No board or service access.

Authenticate the complete original case, generation, assignment, tester and
creation proof first. Supply only its immutable complete setup snapshot.
"""
import hashlib,json,re
_TRANSFER={'dearic.'+s for s in ('out','in','land','back','home','end')}
_PUBLIC={'dearic-blocked'}
def _need(ok):
    if not ok:raise ValueError()
def _reduce(h,files):
    def sha(s):return hashlib.sha256(s.encode('ascii')).hexdigest()
    def unique(pairs):
        _need(len(pairs)==len(dict(pairs)))
        return dict(pairs)
    raw=files["request.permit"]
    p=raw.split("|")
    proof=files["creation.proof"]
    _need(files["setup.used"]==raw and sha(raw)==h["request"] and len(p)==12
        and p[:7]==["A766","W3","dearic1194",h["actor"],h["attempt"],h["generation"],h["native"]]
        and re.fullmatch("[a-f0-9]{32}",p[7]) and int(p[7],16) and p[7]!=p[4]
        and p[11]==sha(proof) and proof.split("|")==p[:11]+[h["birth"],h["authority"]])
    born,lo,hi=map(int,p[8:11])
    _need(born==h["created"] and 0<=lo-born<=120000 and lo<hi==min(lo+600000,h["expires"]))
    _need(set(files)<=_TRANSFER|{'request.permit','creation.proof','setup.used','setup.json'})
    names={"request.permit","creation.proof","setup.used","setup.json"}
    data=files["setup.json"]
    _need(sha(data)==h["setup"])
    r=json.loads(data,object_pairs_hook=unique)
    keys=dict(actor=p[3],recipe=p[2],generation=p[5],attempt=p[4],nonce=p[7],request_sha=h["request"])
    _need(all(r[k]==v for k,v in keys.items()) and type(r['observed_ms']) is int
          and lo<=r['observed_ms']<min(hi,(h['observed']+1)*1000))
    _need(set(r)==set(keys)|{'observed_ms','status','reason'} and r['status']=='hold'
          and r['reason']=='dearic-blocked' and set(files)-_TRANSFER==names)
    return '0 dearic-blocked'

def blocked1433(h, reduced, markers, observed_ms):
    """Only after E1358 validates the full retired setup and stable complete snapshot."""
    import hashlib, math
    def seal(s):
        return hashlib.sha256(s.encode("ascii")).hexdigest()
    try:
        if reduced != "0 dearic-blocked" or not re.fullmatch("[a-f0-9]{32}",h["attempt"]):
            return "unknown"
        if not markers:
            return "origin-before-send"
        if set(markers) not in ({"dearic.out","dearic.in"},{"dearic.out","dearic.in","dearic.land"}):
            return "unknown"
        out,reply=markers["dearic.out"],markers["dearic.in"]
        a=out.split("|")
        if len(a)!=5 or a[-1]!=h["request"] or not all(math.isfinite(float(v)) for v in a[:4]) or float(a[3])<0:
            return "unknown"
        b=reply.split("|")
        if b[0]!=seal(out):
            return "unknown"
        if b[1:]==["dearic-blocked"] and len(markers)==2:
            return "talus-a-probe"
        if (len(b)!=5 or b[1]!="4158.0" or b[3]!="5454.0" or not math.isfinite(float(b[2]))
            or not b[4].isdigit() or not h["start"]<=int(b[4])<=observed_ms):
            return "unknown"
        if len(markers)==2:
            return "origin-recheck"
        if markers["dearic.land"]==seal(reply):
            return "talus-arrival-or-first-preview"
    except (KeyError,ValueError,TypeError,AttributeError,OverflowError):
        pass
    return "unknown"

def _stage(h,files):
    reduced=_reduce(h,files)
    _need(reduced=="0 dearic-blocked")
    return blocked1433(dict(h,start=int(files["request.permit"].split("|")[9])),reduced,{k:files[k] for k in _TRANSFER if k in files},
                       json.loads(files["setup.json"])["observed_ms"])
