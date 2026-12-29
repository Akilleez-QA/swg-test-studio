"""Construct inactive, Nashal-only transport sources from the original operator."""
from pathlib import Path
from hashlib import sha256

SPEC='0a571825f9c78f7f9b31a846fed97f7963ddc6e5f39338c534a7362f3f449b40'
PREVIOUS='b51e1c95b5881bb2cc4741525be47098a8b295395a6afc054c5e1d8f0d81debf'
POINTS=((4158,5454),(4198,5434),(4188,5466),(4204,5466),(4198,5434))
def project(base,spec):
    if sha256(spec.read_bytes()).hexdigest()!=SPEC:raise ValueError('P16 changed')
    out={}
    def edit(name,a,b,count=1):
        text=out.get(name,(base/name).read_text())
        if text.count(a)!=count:raise ValueError(name)
        out[name]=text.replace(a,b)
    for name in ('survey.mjs','fresh_requirements.py'):edit(name,PREVIOUS,SPEC)
    edit('fresh_queue.py','dearic1194-west','nashal1194-7-7')
    edit('handoff.py','float(a[0])==44 and float(a[2])==-3002','float(a[0])==4158 and float(a[2])==5454')
    edit('test_transfer1335.py','|44|10|-3002|','|4158|10|5454|',2)
    edit('survey.mjs','[[44,-3002],[88,-3010],[56,-3024],[70,-3040],[88,-3010]]',
         str(list(map(list,POINTS))))
    edit('survey.mjs','p[0]-425,p[2]+3000)<=400','p[0]-4360,p[2]-5251)<=350')
    edit('survey.mjs','        need(!pose||',"""        need([p,row.world,row.world_xyz,a.position].every(v=>vector(v)&&
          [v[0],v[2]].every(n=>4096<=n&&n<6144)), 'tile')
        need(!pose||""")
    edit('dearic1335.py','         and len(out["receipts"])==108',f'''         and all(all(type(n) in (int,float) for n in p["xyz"])
                 and math.hypot(p["xyz"][0]-a,p["xyz"][2]-b)<=.12
                 for p,(a,b) in zip(r["points"],{POINTS!r}))
         and math.hypot(r["points"][2]["xyz"][0]-4360,r["points"][2]["xyz"][2]-5251)<=350
         and len(out["receipts"])==108''')
    edit('test_dearic1335.mjs',"  assert.equal(r.home,true)",'''  assert.deepEqual(r.points.map(({xyz:[x,y,z]})=>[x,z]),[[4158,5454],[4198,5434],[4188,5466],[4204,5466],[4198,5434]])
  assert.equal(r.home,true)''')
    return out
