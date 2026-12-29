"""One fixed point per signed receipt, only on a matching future release."""
from pathlib import Path
import json
OFFSETS=[[0,3],[3,0],[-3,0],[0,-3]]
CAUSES=['terminal-traffic-'+c for c in ('local','player','combat','attack','aggressive')]

def adapt(root):
    files=('wire1192.py','mission1192.mjs','holds1189.py')
    src={k:(Path(root)/k).read_text() for k in files}
    def edit(k,a,b):
        if src[k].count(a)!=1:raise ValueError('incompatible host')
        src[k]=src[k].replace(a,b)
    wire,peer,holds=files
    edit(wire,'offset_xz=[0,3]', 'offsets_xz='+repr(OFFSETS))
    edit(wire,'math.hypot(x-a,z-c-3)<=.121',
         'any(math.hypot(x-a-dx,z-c-dz)<=.121 for dx,dz in phase(ENT)["offsets_xz"])')
    edit(peer,'Math.hypot(position[0]-point[0],position[2]+3-point[2])<=slack',
         json.dumps(OFFSETS)+'.some(([dx,dz])=>Math.hypot(position[0]+dx-point[0],position[2]+dz-point[2])<=slack)')
    edit(holds,"'terminal-traffic', 'terminal-water'",repr(['terminal-traffic',*CAUSES,'terminal-water'])[1:-1])
    return src
