"""Additive C766 protocol membership, separate from legacy requester identity."""
import json,os,re,sys,time,secrets
from contextlib import closing
from pathlib import Path

EXTRA=('W4','W5','W6','W9','W10','W11')
ALL=tuple(f'W{i}' for i in range(2,12))
FIELD='pool1468'
def need(ok):
    if not ok: raise ValueError('Ineligible protocol membership')

def approval(root,ref):
    from swg_test_studio import pull_board as b
    data=(root/b.verify(root,ref,{'approvals'})['path']).read_bytes()
    need(b.sha(data)==ref['sha256'])
    doc=json.loads(data)
    b.verify(root,dict(path=doc['source'],sha256=doc['sha256']),{'inbox'})
    routes=doc['routes']
    need(doc['coordinator']=='W1' and set(routes)==set(EXTRA) and len(set(routes.values()))==len(EXTRA)
         and all(re.fullmatch('[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',v) for v in routes.values()))
    return routes

def check_state(root,state):
    from swg_test_studio import pull_board as b
    from swg_test_studio.authority import effective
    info=recovery.original(root)
    need(state['root']==str(root) and state['inode']==info[2] and state['format']==2)
    seen=set(effective(state).values())|{m['fingerprint'] for m in state['members'].values()}
    for row in state[recovery.FIELD]:
        seen.update(row['prior'].values())
        seen.update(row['current'].values())
    pool=state.get(FIELD,{})
    need(set(pool)<=set(EXTRA))
    for role,row in pool.items():
        m=row['member']
        need(row['previous']==b.fingerprint(state['members'].get(role)) and row['inode']==state['inode']
             and row['root']==str(root) and row['authorization']==REF
             and m==dict(actor=role,capabilities=['protocol'],slots=[],surfaces=[],authorization=REF,
                         fingerprint=b.hex_digest(m['fingerprint']))
             and m['fingerprint'] not in seen and b.hex_digest(row['revision']))
        seen.add(m['fingerprint'])
    return pool

def member(root,state,role):
    from swg_test_studio import pull
    if role not in EXTRA:return pull.member_ok(root,state,role)
    approval(root,REF)
    row=check_state(root,state)[role]
    return pull.member_ok(root,dict(state,members={role:row['member']}),role)

def enroll(root,state):
    from swg_test_studio import pull, pull_board as b
    from fresh_queue import _held
    pool=dict(check_state(root,state))
    need(not pool)
    routes=approval(root,REF)
    occupied={j['tester'] for j in _held(state,testers=True)}
    need(not occupied.intersection(EXTRA))
    for role in EXTRA:
        old=state['members'].get(role)
        need(old is None or old['capabilities']==[] and old['slots']==[] and old['surfaces']==[])
    for role in EXTRA:
        revision=secrets.token_hex(32)
        path=recovery.store(root,role,revision,True)
        digest=b.make_key(path)['fingerprint']
        with path.open('rb') as f: os.fsync(f.fileno())
        need(digest==b.key_hash(root,path))
        record=dict(actor=role,capabilities=['protocol'],slots=[],surfaces=[],authorization=REF,fingerprint=digest)
        # Use the standard operator policy without modifying requester records.
        shadow=dict(state,members=dict(state['members']))
        pull.authorize(root,shadow,record)
        pool[role]=dict(member=shadow['members'][role],root=str(root),inode=state['inode'],
                        authorization=REF,previous=b.fingerprint(state['members'].get(role)),revision=revision)
    need(check_state(root,dict(state,pool1468=pool))==pool and approval(root,REF)==routes)
    return pool

def resolve(root,state,role):
    from swg_test_studio import pull_board as b
    routes=approval(root,REF)
    need(role in EXTRA and os.environ.get('CODEX_THREAD_ID')==routes[role] and
         os.getenv('SWG_PULL_ACTOR',role)==role and not os.getenv('SWG_PULL_KEY_FILE') and
         os.getenv('SWG_PULL_BOARD',str(root))==str(root))
    m=member(root,state,role)
    path=recovery.store(root,role,state[FIELD][role]['revision'])
    need(secrets.compare_digest(m['fingerprint'],b.key_hash(root,path)))
    return role,path

def read(root):
    import sqlite3
    info=recovery.original(root)
    with closing(sqlite3.connect(info[0].as_uri()+'?mode=ro',uri=True)) as con:
        con.execute('PRAGMA query_only=ON')
        state=json.loads(con.execute('SELECT body FROM board WHERE id=1').fetchone()[0])
    check_state(root,state)
    return state

def run(root,mode):
    import managed,beta264,capacity1468
    from swg_test_studio import pull_board as b
    from swg_test_studio.authority import effective
    routes=approval(root,REF)
    old=json.loads((recovery.HERE/'routes.json').read_text())
    from continuity1277 import w7route
    need(not set(routes.values()).intersection([*old.values(),w7route()]))
    if mode=='check':
        role,=[k for k,v in routes.items() if v==os.environ.get('CODEX_THREAD_ID')]
        resolve(root,read(root),role)
        return dict(role=role,protocol=True,started=False)
    who,key=managed.select(root)
    need(who=='W1')
    if mode=='capacity':
        state=beta264.snapshot(root,who,key)
        check_state(root,state)
        result=capacity1468.capacity(root,state)
        for role in state.get(FIELD,{}):
            result['roles'][role].update(fresh_protocol=True)
        return result
    need(mode=='enroll')
    db=recovery.original(root)[0]
    with b.closing_database(db) as con:
        con.execute('BEGIN IMMEDIATE')
        state=json.loads(con.execute('SELECT body FROM board WHERE id=1').fetchone()[0])
        need(effective(state)['W1']==b.key_hash(root,key))
        if FIELD in state:
            need(set(check_state(root,state))==set(EXTRA))
            return dict(existing=EXTRA)
        pool=enroll(root,state)
        state[FIELD]=pool
        b.audit(con,who,'fresh-protocol-enrollment','',dict(roles=EXTRA,authorization=REF,commitment=b.fingerprint(pool)))
        need(con.execute('UPDATE board SET body=? WHERE id=1',(json.dumps(state,allow_nan=False),)).rowcount==1)
        con.commit()
    return dict(registered=EXTRA,started=False)

if __name__=='__main__':
    try:
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        sys.path.insert(1,str(Path(__file__).resolve().parent.parent))
        import driver1250
        driver1250.engine()
        import recovery
        from pool_policy import REF
        _,path,mode=sys.argv
        print(json.dumps(run(Path(path),mode)))
    except Exception as e:
        sys.exit('Stop. Preserve registrations. '+type(e).__name__)
else:
    import recovery
    from pool_policy import REF
