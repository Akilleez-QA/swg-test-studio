"""Isolated synthetic group and collision checks on the real installed packages."""
from pathlib import Path
import sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import driver1250 as d
m,local=d.engine()
import fresh_operator as op
import fresh_peer,archive1210
from swg_test_studio import pull_board as b, driver_claim
from unittest.mock import patch
from copy import deepcopy

def rejects(fn,*args):
    try:fn(*args)
    except ValueError:return
    raise AssertionError("unexpected acceptance")

assert m is fresh_peer.parity is op.parity
assert Path(b.__file__).resolve().parent.parent==d.HOST
r=dict(build="a"*64,generation=archive1210.GEN,scenes=["s"],endpoint="test",realm="test",setup="c"*64)
review=dict(generation=r["generation"],inverse=False,old_processes_ended=True)
s=dict(root="test",inode=3,epoch=1,realm=r,jobs={"Controller-iter27-maintenance":dict(review1198=review)},fresh766={},fresh_actors={})
with tempfile.TemporaryDirectory() as home,patch.object(m,"LEASE",Path(home)/"lease"):
    m.LEASE.mkdir(mode=0o700)
    for who,(case,v,prefix) in d.CASES.items():
        j=s["fresh766"][case]=dict(tester=who,version=v,attempt=prefix+"a"*22,stage="offered",status="assigned",started=None,action=False,world=False,driver_active=False,events=[],generation=r["generation"],realm=r,locks=["slot:"+who])
        grant=fresh_peer._grant(s,j)
        review["group"]=grant["group"]
        assert d.match(s,who,m,local)==case
        for key,value in (("version",v+1),("attempt","f"*32),("action",True),("started",1),("birth",{}),("driver_active",True)):
            with patch.dict(j,{key:value}):rejects(d.match,s,who,m,local)
        with patch.dict(review,group="f"*64):rejects(d.match,s,who,m,local)
        members={w:dict(world=False,attempt=w,locks=["slot:"+w]) for w in ("theta","beta")}
        book=dict(shared_v1=grant["group"],members=members)
        driver_claim.persist(m.LEASE,book)
        original=deepcopy(book)
        op._check_shared_driver(grant)
        for g in (dict(grant,group="e"*64),dict(grant,attempt="beta"),dict(grant,locks=["slot:theta"])):
            rejects(op._check_shared_driver,g)
        assert driver_claim.manifest(m.LEASE)==original
        print(who,"original engine and current board reader, retained group, spent and collision checks passed")
