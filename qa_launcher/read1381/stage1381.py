"""Original W8 retired placement only, matched to the signed pre-poll request."""
import os,sys,json,inspect,re,hashlib,stat,fcntl,pwd
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'jobs1366-studio'/'qa_launcher'))
import driver1250 as driver
GEN='<ACCEPTED_GENERATION>'
PREFIX='<ATTEMPT_PREFIX>'
CASE='Controller-P13-219'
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
    _need(sha(raw)==h["request"] and len(p)==12
        and p[:7]==["A766","W8","chronicles219",h["actor"],h["attempt"],h["generation"],h["native"]]
        and re.fullmatch("[a-f0-9]{32}",p[7]) and int(p[7],16) and p[7]!=p[4]
        and p[11]==sha(proof) and proof.split("|")==p[:11]+[h["birth"],h["authority"]])
    born,lo,hi=map(int,p[8:11])
    _need(born==h["created"] and 0<=lo-born<=120000 and lo<hi==min(lo+180000,h["expires"]))
    stage="no-transfer-marker"
    if "chronicles.out" in files:
        out=files["chronicles.out"]
        header="|".join(("A766",p[2],h["request"],p[3],p[4],p[5],p[7],p[10]))+"|"
        _need(out.startswith(header) and re.fullmatch("[1-9][0-9]{0,18}",out[len(header):]))
        stage="outbound"
    if "chronicles.in" in files:
        _need(stage=="outbound" and files["chronicles.in"]==files["chronicles.out"])
        stage="inbound"
    if "setup.used" not in files:
        _need(stage=="no-transfer-marker" and "setup.json" not in files)
        return stage+" no-use-marker"
    _need(files["setup.used"]==raw)
    if "setup.json" not in files:return stage+" used-no-receipt"
    data=files["setup.json"]
    r=json.loads(data,object_pairs_hook=unique,parse_constant=lambda x:_need(False))
    keys=dict(actor=p[3],recipe=p[2],generation=p[5],attempt=p[4],nonce=p[7],request_sha=h['request'])
    _need(all(r[k]==v for k,v in keys.items()) and type(r['observed_ms']) is int and lo<=r['observed_ms']<hi)
    if r["status"]=="hold":
        _need(set(r)==set(keys)|{'observed_ms','status','reason'} and type(r['reason']) is str and 0<len(r['reason'])<=80)
        return stage+" "+_OUTPUT.get(r["reason"],"setup-hold-unknown")
    _need(stage=="inbound" and r["status"]=="ready" and set(r)==_READY)
    return stage+" ready-envelope"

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
        _need(names<=allowed)
        values={k:_read(fd,k) for k in names}
        answer=_reduce(h,{k:v[0] for k,v in values.items()})
        _need(set(os.listdir(fd))==names and owner==identity() and
              all(_file(os.stat(k,dir_fd=fd,follow_symlinks=False))==v[1] for k,v in values.items()))
        return answer
    finally:
        os.close(fd)
        os.close(outer)

def program(t,h,volume):
    source="import os,stat,fcntl,hashlib,json,re\\n_LIMIT=4096\\n".replace("\\n","\n")
    import holds1189,wire1192
    source+="_OUTPUT="+repr(holds1189._OUTPUT[CASE])+"\n_READY="+repr(wire1192.COMMON|wire1192.POSE|wire1192.MORE[CASE])+"\n_TRANSFER="+repr(_TRANSFER)+"\n"
    for fn in (_need,volume._identity,volume._directory,volume._file,volume._read,_reduce,_snapshot):
        source+=inspect.getsource(fn)+"\n"
    return (source+"print(_snapshot(*json.loads("+ascii(json.dumps([t,h]))+")))\n").encode()

_TRANSFER={"chronicles.in","chronicles.out"}

def main():
    driver.engine()
    import managed,beta264,service1366 as v,fresh_exchange as x,fresh_volume as volume
    from swg_test_studio.pull_board import verify,fingerprint as pin
    from swg_test_studio.store import read_json
    from swg_test_studio import parity
    _need(len(sys.argv)==2)
    root=Path(sys.argv[1])
    role,key=managed.select(root)
    _need(role=="W8")
    def check():
        s=beta264.snapshot(root,role,key)
        j=s['fresh766'][CASE]
        _need(s['realm']['generation']==j['generation']==GEN and j['attempt'].startswith(PREFIX)
            and j['id']==CASE and j['tester']==role and j['version']==51 and j['status']=='submitted'
            and j['stage']=='retired' and not j['driver_active'] and not j['events'] and not j['action']
            and j['exit']==dict(process_ended=True,ordinary_logout=False,frame='loggedOut',world_entered=None)
            and j['expected'].startswith('<EXPECTED_PREFIX>') and j['report']['sha256'].startswith('<REPORT_PREFIX>')
            and ('review' not in j or j['review']['reviewer']=='W1' and j['outcome']==j['review']['outcome']=='partial' and j['review']['expected']==j['expected'])
            and j['recipe']=='chronicles219' and j['revision']==v.q._code(j['recipe']))
        v.validate(root,s,j)
        v.c.view(root,s)
        b=j['birth']
        _need(b==s['fresh_actors'][j['attempt']] and b['roster_confirmed'] is True and
              b['creation_receipt_sha']==pin([j['authorization_sha'],{k:t for k,t in b.items() if k!='creation_receipt_sha'},
                   j['member'],j['generation'],j['serial']]))
        ref=verify(root,j['report'],{'evidence'})
        _need(ref['path']=='evidence/'+j['attempt']+'/fresh.json')
        doc=read_json(root/ref['path'])
        _need(pin(doc)==j['expected'] and doc['authorization']==j['authorization_sha']
              and doc['creation']==b['creation_receipt_sha'] and all(doc[k]==j[k] for k in
              ('id','attempt','tester','generation','recipe','events')))
        result=doc['result']
        receipts=result['receipts']
        _need(result['measured'] is False and result['issue']==j['issue']=='world-ValueError'
             and result['site']=='fresh_operator.py:53' and result['last_progress']=='round_start'
             and result['expected_event']=='reply' and result['received_event']=='failed'
             and result['world_stop']=='placement' and result['matched_replies']==0
             and x._hex(receipts['request_sha']) and receipts['setup_sha'] is None)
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
    import holds1189
    _need(len(response)==2 and response[0] in ('no-transfer-marker','outbound','inbound')
          and response[1] in (set(holds1189._OUTPUT[CASE].values())|{'no-use-marker','used-no-receipt','setup-hold-unknown','ready-envelope'})
          and (j,r,observed)==check() and t==volume._descriptor(root))
    print(*response)

if __name__=='__main__':
    try:main()
    except Exception:sys.exit(ERR)
