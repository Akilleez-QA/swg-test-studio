"""Exercise both original receipt and peer seams against synthetic poses."""
import subprocess,sys,tempfile
from pathlib import Path
from project import adapt,OFFSETS,CAUSES

host=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(host))
src=adapt(host)
with tempfile.TemporaryDirectory() as d:
    for k,s in src.items():(Path(d)/k).write_text(s)
    try:adapt(d)
    except ValueError:pass
    else:raise AssertionError('double application')
    sys.path.insert(0,d)
    import wire1192 as w,holds1189 as h
    from test_prior1411 import make
    for code in CAUSES+['terminal-traffic','terminal-abort']:
        assert h.public_hold(w.ENT,code)=='setup-hold-'+code
        assert h.public_hold(w.SHOP,code)==h.UNKNOWN
        assert h.public_hold(w.ENT,code+'x')==h.UNKNOWN
    _,_,row=make((w.ENT,"W3","entertainer367"))
    a=[3528,5,-4804]
    for x,z in OFFSETS+[[2,2],[3,3],[0,0],[0,3.2],[1,3]]:
        b=[a[0]+x,5,a[2]+z]
        r=dict(row,fixture='birth1391',scene='tatooine',parent='0',target='44',actor_xyz=a,world_xyz=a,
            target_xyz=b,target_world_xyz=b,posture=0,level=90,solo=True,specialty='intEntertainer',
            template='object/tangible/terminal/terminal_mission_entertainer.iff',profession='entertainer_1a',
            until_ms=32000,range=(x*x+z*z)**.5)
        try:w.ready(w.ENT,r)
        except ValueError:assert [x,z] not in OFFSETS
        else:assert [x,z] in OFFSETS
        for change in [dict(target_world_xyz=[0,0,0]),dict(range=6),dict(level=89),dict(solo=False)]:
            try:w.ready(w.ENT,dict(r,**change))
            except ValueError:continue
            raise AssertionError('unsafe receipt')
    js=src['mission1192.mjs']
    head=js[js.index('const vector='):js.index('function contact1391')]
    subprocess.run(['node','--input-type=module','-e',head+"""
import assert from 'node:assert/strict'
for(const [x,z] of [[0,3],[3,0],[-3,0],[0,-3]])assert(atTerminal([3528,5,-4804],[3528+x,5,-4804+z]))
for(const [x,z] of [[3,3],[2,2],[0,0],[0,3.3]])assert(!atTerminal([3528,5,-4804],[3528+x,5,-4804+z]))
"""],check=True)
    subprocess.run(['node','--check',str(Path(d)/'mission1192.mjs')],check=True)
print('Four poses, guards, hold isolation and duplicate projection verified')
