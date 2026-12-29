import os
import sys, tempfile, subprocess,shutil
from project import project,Path
base=Path(sys.argv[1]).resolve()
out=project(base,Path(sys.argv[2]))
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name,text in out.items():
        if name.endswith('.py'):compile(text,name,'exec')
        (d/name).write_text(text)
    for name in ['observer.mjs','quest_world541.mjs']:
        (d/name).symlink_to(base/name)
    subprocess.run(['node','--test','test_dearic1335.mjs'],cwd=d,check=True)
    subprocess.run([sys.executable,'-B','-m','unittest','test_transfer1335'],env=dict(os.environ,PYTHONPATH=str(base)),cwd=d,check=True)
    probe="""from dearic1335 import complete
from hashlib import sha256
points=[dict(point=k,xyz=[a,8,b]) for k,(a,b) in zip("ADCBD",[(4158,5454),(4198,5434),(4188,5466),(4204,5466),(4198,5434)])]
out=dict(issue=None,report=dict(held=None,home=True,pedestrianOnly=True,placementApproved=False,meetingArea=None,foliage=None,points=points),
         receipts=[sha256(str(n).encode()).hexdigest() for n in range(108)])
assert complete(out)
for p in points:
    p['xyz'][0]+=1
    assert not complete(out)
    p['xyz'][0]-=1
points[2]['xyz'][1]=0
assert not complete(out)
"""
    subprocess.run([sys.executable,'-B','-c',probe],env=dict(os.environ,PYTHONPATH=str(base)),cwd=d,check=True)
