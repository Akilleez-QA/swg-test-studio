"""Synthetic local board only. No service, operator selections or live files."""
import sys,os,json,sqlite3,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
root=Path(__file__).resolve().parents[2]
sys.path.extend(map(str,(root/'qa_launcher',root/'disposable',root)))
import types
sys.modules['pool_policy']=types.SimpleNamespace(REF=None)
sys.modules['continuity1277']=types.SimpleNamespace(w7route=lambda:'original')
sys.modules['beta264']=types.SimpleNamespace(snapshot=lambda root,role,key:p.read(root))
import pool1468 as p,managed,recovery as r
from swg_test_studio import pull_board as b
def rejects(fn):
    try: fn()
    except (ValueError,KeyError,RuntimeError,StopIteration): return
    raise AssertionError('unexpected acceptance')
with tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp).resolve()
    root=base/'board'
    folder=root/b.DIRECTORY
    folder.mkdir(mode=0o700,parents=True)
    for d in ('approvals','inbox'): (root/d).mkdir()
    (root/'inbox/test').write_text('synthetic supervisor')
    routes={role:'00000000-0000-0000-0000-'+str(i).zfill(12) for i,role in enumerate(p.EXTRA)}
    (root/'approvals/test').write_text(json.dumps(dict(routes=routes,coordinator='W1',source='inbox/test',sha256=b.sha(b'synthetic supervisor'))))
    p.REF=b.pinned(root,'approvals/test')
    db=folder/'queue.sqlite3'
    con=sqlite3.connect(db)
    con.executescript('CREATE TABLE board(id INTEGER PRIMARY KEY,body TEXT);CREATE TABLE audit(stamp,actor,action,job,data);')
    manager=base/'manager'
    who=b.make_key(manager)['fingerprint']
    members={role:dict(actor=role,slots=[],surfaces=[],fingerprint=b.fingerprint(role),capabilities=[],authorization=None) for role in p.EXTRA[:-1]}
    jobs={role:dict(status='running',tester=role,bindings={'actor':f'qa0{i}'},locks=[f'slot:qa0{i}']) for i,role in enumerate(('W3','W8','W2'),1)}
    original=dict(root=str(root),inode=db.stat().st_ino,manager='a'*64,format=2,members=members,
       jobs={},holds={},setup={'slots':{}},fresh766=jobs,owner_recovery1233=[dict(roles=['W1'],root=str(root),inode=db.stat().st_ino,
       prior={'W1':'a'*64},current={'W1':who},prior_member={})])
    con.execute('INSERT INTO board VALUES(1,?)',(json.dumps(original),))
    con.commit()
    here=base/'launcher'
    here.mkdir()
    (here/'routes.json').write_text('{}')
    with patch.object(r,'HERE',here),patch.object(managed,'select',return_value=('W1',manager)),patch.object(r.pwd,'getpwuid',return_value=type('Home',(),dict(pw_dir=str(base)))):
        bad=json.loads(json.dumps(original))
        bad['fresh766']['W3']['tester']='W4'
        rejects(lambda:p.enroll(root,bad))
        assert p.run(root,'enroll')['registered']==p.EXTRA
        assert p.run(root,'enroll')['existing']==p.EXTRA
        state=p.read(root)
        assert {k:v for k,v in state.items() if k!=p.FIELD}==original
        assert len({row['member']['fingerprint'] for row in state[p.FIELD].values()})==6
        assert con.execute('select count(*) from audit').fetchone()[0]==1
        assert p.run(root,'capacity')['unreserved']==7
        for role in p.EXTRA:
            with patch.dict(os.environ,{'CODEX_THREAD_ID':routes[role]},clear=True):
                assert p.run(root,'check')['role']==role
                rejects(lambda:p.resolve(root,state,'W11' if role!='W11' else 'W4'))
        with patch.object(managed,'select',return_value=('W3',manager)):rejects(lambda:p.run(root,'enroll'))
        from check_ordinary import exercise
        exercise(root,json.loads(json.dumps(state)),routes,rejects)
        state[p.FIELD]['W4']['member']['capabilities'].append('maintenance')
        rejects(lambda:p.check_state(root,state))
        (root/'inbox/test').write_text('changed')
        rejects(lambda:p.approval(root,p.REF))
    con.close()
print('Six independent checks, manager-only registration, requester preservation, overlap and approval guards passed')
