"""Only the original tester, retired survey, published M30 and original setup digest."""
import os,sys,json,inspect,re,hashlib,stat,fcntl,pwd
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'jobs1335-studio'/'qa_launcher'))
import driver1250 as driver
GEN='<ACCEPTED_GENERATION>'
PREFIX='<RETIRED_PREFIX>'
SETUP='<SETUP_PREFIX>'
CASE='Controller-P16-1194'
ERR='Unknown. Keep retired.'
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
    prev=None
    names={"request.permit","creation.proof","setup.used","setup.json"}
    observed=lo
    for index in range(108):
        if index:
            base='read.%d.'%index
            names.update(base+key for key in ('arm','used','json'))
            _need(files[base+'used']==files[base+'arm']=='|'.join(('A766',h['request'],p[7],prev,str(index))))
            data=files[base+'json']
        else:
            data=files['setup.json']
            _need(sha(data)==h['setup'])
        r=json.loads(data,object_pairs_hook=unique)
        keys=dict(actor=p[3],recipe=p[2],generation=p[5],attempt=p[4],nonce=p[7],request_sha=h['request'])
        _need(all(r[k]==v for k,v in keys.items()) and type(r['observed_ms']) is int
            and observed<=r['observed_ms']<min(hi,(h['observed']+1)*1000))
        observed=r['observed_ms']
        if r['status']=='hold':
            _need(set(r)==set(keys)|{'observed_ms','status','reason'} and type(r['reason']) is str
                  and re.fullmatch('[a-z0-9-]{1,48}',r['reason']) and set(files)-_TRANSFER==names)
            return '%d %s'%(index,r['reason'] if r['reason'] in _PUBLIC else 'unknown')
        _need(r['status']=='ready' and type(r['index']) is int and r['index']==index and index<107)
        prev=sha(data)
    raise ValueError()

def footing1363(h, reduced, markers, observed_ms):
    """Only after E1358 validates the full retired setup and stable complete snapshot."""
    import hashlib, math
    def seal(s):
        return hashlib.sha256(s.encode("ascii")).hexdigest()
    try:
        if reduced != "0 dearic-footing" or not h["attempt"].startswith(PREFIX):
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
        if b[1:]==["dearic-footing"] and len(markers)==2:
            return "talus-a-probe"
        if (len(b)!=5 or b[1]!="44.0" or b[3]!="-3002.0" or not math.isfinite(float(b[2]))
            or not b[4].isdigit() or not h["created"]<=int(b[4])<=observed_ms):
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
    _need(reduced=="0 dearic-footing")
    return footing1363(h,reduced,{k:files[k] for k in _TRANSFER if k in files},
                       json.loads(files["setup.json"])["observed_ms"])

def _snapshot(target,h):
    cwd=target["cwd"]
    _need(os.path.realpath(cwd)==cwd and target["generation"]==h["generation"])
    os.chdir(cwd)
    st=os.stat(".")
    _need([st.st_dev,st.st_ino,os.geteuid()]==[target[k] for k in ("dev","ino","uid")])
    name,actor="studioAuto766",h["actor"]
    _need(re.fullmatch("[1-9][0-9]{0,18}",actor) and 1<int(actor)<2**63)
    flags=os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW
    outer=os.open(name,flags)
    fd=os.open(actor,flags,dir_fd=outer)
    try:
        fcntl.flock(fd,fcntl.LOCK_SH|fcntl.LOCK_NB)
        def identity():
            entry=os.fstat(fd)
            _need(stat.S_IMODE(entry.st_mode)==0o700 and os.path.samestat(entry,os.stat(actor,dir_fd=outer,follow_symlinks=False)))
            return _directory(name,outer)+_identity(entry)
        owner=identity()
        names=set(os.listdir(fd))
        allowed={"request.permit","creation.proof","setup.used","setup.json"}|_TRANSFER
        allowed.update("read.%d.%s"%(n,k) for n in range(1,108) for k in ("arm","json","used"))
        _need(names<=allowed)
        values={k:_read(fd,k) for k in names}
        answer=_stage(h,{k:v[0] for k,v in values.items()})
        _need(set(os.listdir(fd))==names and owner==identity() and
              all(_file(os.stat(k,dir_fd=fd,follow_symlinks=False))==v[1] for k,v in values.items()))
        return answer
    finally:
        os.close(fd)
        os.close(outer)

def program(t,h,volume):
    source="import os,stat,fcntl,hashlib,json,re\\n_LIMIT=4096\\n".replace("\\n","\n")
    source+="_PUBLIC="+repr(sorted(_PUBLIC))+"\n_TRANSFER=set("+repr(sorted(_TRANSFER))+")\n"
    source+="PREFIX="+repr(PREFIX)+"\n"
    for fn in (_need,footing1363,_stage,volume._identity,volume._directory,volume._file,volume._read,_reduce,_snapshot):
        source+=inspect.getsource(fn)+"\n"
    return (source+"print(_snapshot(*json.loads("+ascii(json.dumps([t,h]))+")))\n").encode()

_TRANSFER={'dearic.'+s for s in ('out','in','land','back','home','end')}
_PUBLIC=set(['dearic-admission', 'dearic-arm', 'dearic-blocked', 'dearic-body', 'dearic-circle', 'dearic-drift', 'dearic-event', 'dearic-footing', 'dearic-ground', 'dearic-height', 'dearic-length', 'dearic-link', 'dearic-local', 'dearic-order', 'dearic-origin', 'dearic-phase', 'dearic-pin', 'dearic-planet', 'dearic-point', 'dearic-pose', 'dearic-query', 'dearic-receipt', 'dearic-return', 'dearic-role', 'dearic-scene', 'dearic-scope', 'dearic-sight', 'dearic-slope', 'dearic-solid', 'dearic-stale', 'dearic-time', 'dearic-track', 'dearic-traffic', 'dearic-transfer', 'dearic-unknown', 'dearic-used', 'dearic-world', 'ordinary-attached', 'ordinary-authority', 'ordinary-busy', 'ordinary-combat', 'ordinary-condition', 'ordinary-conflict', 'ordinary-immunity', 'ordinary-inactive', 'ordinary-posture', 'ordinary-privilege', 'ordinary-state', 'ordinary-world'])

def main():
    driver.engine()
    import managed,beta264,service1335 as v,fresh_exchange as x,fresh_volume as volume
    from swg_test_studio.pull_board import verify,fingerprint as pin
    from swg_test_studio.store import read_json
    from swg_test_studio import parity
    _need(len(sys.argv)==2)
    root=Path(sys.argv[1])
    role,key=managed.select(root)
    _need(role=="W3")
    def check():
        s=beta264.snapshot(root,role,key)
        j=s['fresh766'][CASE]
        _need(s['realm']['generation']==j['generation']==GEN and j['attempt'].startswith(PREFIX)
            and j['id']==CASE and j['tester']==role and j['version']==6 and j['status']=='submitted'
            and j['stage']=='retired' and not j['driver_active'] and not j['events'] and not j['action']
            and j['exit']==dict(world_entered=True,ordinary_logout=True,frame='loggedOut',process_ended=True)
            and j['review']['reviewer']=='W1' and j['outcome']==j['review']['outcome']=='partial'
            and j['recipe']=='dearic1194' and j['revision']==v.q._code(j['recipe']))
        v.validate(root,s,j)
        v.c.view(root,s)
        b=j['birth']
        _need(b==s['fresh_actors'][j['attempt']] and b['roster_confirmed'] is True and
              b['creation_receipt_sha']==pin([j['authorization_sha'],{k:t for k,t in b.items() if k!='creation_receipt_sha'},
                   j['member'],j['generation'],j['serial']]))
        ref=verify(root,j['report'],{'evidence'})
        _need(ref['path']=='evidence/'+j['attempt']+'/fresh.json')
        doc=read_json(root/ref['path'])
        _need(pin(doc)==j['expected']==j['review']['expected'] and doc['authorization']==j['authorization_sha']
              and doc['creation']==b['creation_receipt_sha'] and all(doc[k]==j[k] for k in
              ('id','attempt','tester','generation','recipe','events')))
        result=doc['result']
        receipts=result['receipts']
        _need(result['measured'] is False and result['issue']==j['issue']=='observation-KeyError'
             and result['site']=='dearic1335.py:87' and result['hold']=='dearic-hold'
             and x._hex(receipts['request_sha']) and x._hex(receipts['setup_sha']) and receipts['setup_sha'].startswith(SETUP))
        return j,receipts,doc['observed']
    j,r,observed=check()
    base=Path(pwd.getpwuid(os.getuid()).pw_dir).resolve(strict=True)/'.swg-test-studio'
    folder=base/'runs'/pin(str(root))/role/GEN/('fresh-'+j['attempt'])
    _need(folder.resolve(strict=True)==folder and root not in folder.parents)
    parity.private(folder,True)
    b=j['birth']
    p=parity.profile_set(folder,[b['slot']])[b['slot']]
    actor=p['characterId']
    _need(x._id(actor) and pin(p)==b['profile'] and b['actor']=='actor_'+pin(['object',actor])
          and b['account']=='account_'+pin(['user',p['username']]) and p['scene']=='tatooine')
    h=dict(actor=actor,attempt=j['attempt'],generation=GEN,native=x.NATIVE,birth=b['creation_receipt_sha'],
           created=b['created_ms'],authority=j['authorization_sha'],request=r['request_sha'],setup=r['setup_sha'],
           expires=j['plan']['expires']*1000,observed=observed)
    descriptor=str(base/'qa220'/(GEN+'.json'))
    _need(os.environ.setdefault('SWG_QA220_VOLUME',descriptor)==descriptor and
          os.getenv('DOCKER_CONTEXT',x._CONTEXT)==x._CONTEXT and
          (not os.getenv('DOCKER_HOST') or os.environ['DOCKER_HOST'].startswith('unix:///')))
    t=volume._descriptor(root)
    _need(t['generation']==GEN)
    run=volume.subprocess
    response=run.run(list(x._COMMAND),input=program(t,h,volume),stdout=run.PIPE,stderr=run.DEVNULL,
                     timeout=10,check=True).stdout.decode('ascii').strip().split()
    _need(len(response)==1 and response[0] in ('origin-before-send','talus-a-probe','origin-recheck',
          'talus-arrival-or-first-preview','unknown') and
          (j,r,observed)==check() and t==volume._descriptor(root))
    print('Footing stage',response[0])

if __name__=='__main__':
    try:main()
    except Exception:sys.exit(ERR)
