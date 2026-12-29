"""Offline only. Static release checks and synthetic Nashal exchange. No service IO."""
from pathlib import Path
import os,sys,json,math,time,statistics,struct
from unittest.mock import patch
sys.path[:0]=[str(Path(__file__).resolve().parent/'candidate'),os.environ['SRC']]
import fresh_queue as q,service1441 as s,review1441 as review
from swg_test_studio import qa194
from swg_test_studio.model import loads
from swg_test_studio.pull_board import fingerprint as pin
p=s.c.prior.prior.prior.prior.prior.prior
assert p.__name__=='common1198' and p.prior.__name__=='common1193'
def replay():
    # M33 through M28 each after() calls effective -> M27.effective,
    # and M33 view() calls after again. Both M27 and M26 also
    # call scope, two target, after -> effective, readback.
    for i in range(7):p.effective(False)
    for m in (p,p.prior):
        for i in range(4):m._sealed()
        m.effective(False)
def seconds(f):
    t=time.perf_counter();f();return time.perf_counter()-t
def f32(x):return struct.unpack('f',struct.pack('f',x))[0]
def travel():
    a=(4158,5454)
    ms=0
    for b,count in [((4198,5434),34),((4188,5466),26),((4204,5466),16),((4198,5434),26)]:
        last=a
        for n in range(1,count+1):
            nxt=tuple(f32(x+(y-x)*n/count) for x,y in zip(a,b))
            ms+=math.ceil(math.dist(nxt,last)*1000/1.35)+2
            last=nxt
        a=b
        ms+=102
    return ms/1000
def fixture():
    case='Controller-P16-1194'
    j=dict(id=case,tester='W3',recipe='dearic1194',phase1441=True,attempt='a'*32)
    state=dict(fresh766={case:j},jobs={s.c.MAINTENANCE:dict(inspection={})},
               history=[dict(version=n,sha256=pin(n),source='test'*100) for n in range(2048)])
    body=json.dumps(state)
    memo=q._NashalHistory()
    def full(*a,**kw):
        replay()
        return dict(marker='fake')
    with patch.object(s,'accepted',side_effect=full) as old,patch.object(review,'scope') as scope,patch.object(q,'verify') as verify,patch.object(qa194,'accepted',return_value='fake') as live:
        def call():
            snap=loads(body,max_bytes=1<<28)
            memo.deployment(Path('.'),snap,snap['fresh766'][case],pin(snap))
        cost=seconds(lambda:[call() for i in range(107) for _ in ('arm','poll') for _ in ('pre','post')])
        assert old.call_count==1 and scope.call_count==live.call_count==verify.call_count==427
        return len(body),cost
if __name__=='__main__':
    t=[seconds(replay) for _ in range(3)]
    n,cost=fixture()
    print(json.dumps(dict(static_seconds=t,minimum_guards=428,synthetic_bytes=n,walk_s=travel(),
        old_projected_s=statistics.median(t)*428+travel(),candidate_component_s=cost,
        candidate_component_plus_walk_s=cost+travel(),budget_s=600),indent=2))
