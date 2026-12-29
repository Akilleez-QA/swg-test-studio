from pathlib import Path
from hashlib import sha256
import difflib,sys
root=Path(__file__).resolve().parent
def project(base):
    pins={'batch1198.py':'d8bb6bb982b1ad335880dcba26ea318c96ffe919f1dabc01adc5b1c90b976fa5','batch_host1176.mjs':'9e9e5bd0ee32b7e7d0c350e74e1a5d2fe6ffdb1206893f3caf7f32ed18433256','batch_adapters1176.mjs':'dd42b9978fd667947682e3cd9a8196fda2e1b1d917cf1606fa5e203573e6a766','mission1192.mjs':'61d1a748c41fd1e7f1e95709d026db7b5430f8871f121fa6d3a820744186ba7a','wire1192.py':'de0f0360edaed558bb6ae6fb0f77ef436ed39e6e2cda5244b8f2300ce207fa8f'}
    old={k:(base/k).read_text() for k in pins}
    assert all(sha256(old[k].encode()).hexdigest()==v for k,v in pins.items())
    new=old.copy()
    def edit(a,b):
        assert new[k].count(a)==1,a
        new[k]=new[k].replace(a,b)
    def span(a,b,c):
        s=new[k];edit(s[s.index(a):s.index(b,s.index(a))],c)
    k='batch1198.py'
    edit('level solo profession specialty template".split()', 'level solo profession specialty template fixture until_ms".split()')
    k='batch_host1176.mjs'
    edit("level solo profession specialty template'","level solo profession specialty template fixture until_ms'")
    edit("need(exact(row,boardReceipt),'receipt')","need(exact(row,boardReceipt)&&row.fixture==='birth1391'&&Number.isSafeInteger(row.until_ms)&&\n        start<=row.until_ms-30000&&Date.now()<row.until_ms&&row.until_ms+5000<=end,'receipt')")
    k='wire1192.py'
    span('TARGET =','def site(','''SITE = "entertainer-birth-1391"


''')
    span('        return dict(site=SITE','    return dict(site=site(case)', '''        return dict(site=SITE,fixture="birth1391",exterior=True,offset_xz=[0,3],
                    placements=0,starter="mos_eisley",lifetime_ms=30000)
''')
    edit('r["target"]==TARGET','ident(r["actor"]) and r["target"] not in ("6076118","6076126","5226002")')
    edit('and math.dist(r["target_xyz"],ORIGIN)<=.001, "U1192 terminal")','''and r["fixture"]=="birth1391" and type(r["until_ms"]) is type(r["observed_ms"]) is int
         and r["until_ms"]-30000<=r["observed_ms"]<r["until_ms"],"U1391 terminal")''')
    span('    need(any(math.hypot','class Setup(','''    need(math.hypot(a-3528,c+4804)<=2.5 and math.hypot(x-a,z-c-3)<=.121
         and abs(b-y)<.5,"U1391 footprint")


''')
    edit('        ready(t["id"], r)','''        ready(t["id"], r)
        if t["id"]==ENT:
            need(t["tester"]=="W3" and start<=r["until_ms"]-30000 and now<r["until_ms"] and r["until_ms"]+5000<=end,"fixture lifetime")''')
    new[k]+=(root/'cleanup.inc').read_text()
    k='mission1192.mjs'
    span('// U1192.', 'const terminal=', '')
    span('const origin=', 'const bag=', '')
    span('// Ground height','const need=',(root/'contact.inc').read_text())
    edit('const stop=code=>','const contact=contact1391(index,retired,base,delta)\n  const stop=code=>')
    edit("target.target!=='6076126'", """t.tester!=='W3'||target.actor!==actor||target.attempt!==t.attempt||target.generation!==t.generation||
       target.recipe!==t.mode||!id(target.target)||['6076118','6076126','5226002'].includes(target.target)||
       target.until_ms>t.expires*1000||c.retired?.has(target.target)""")
    span('       distance(term.position,origin)',"      return 'terminal'",'''       !same(target.target_xyz,target.target_world_xyz)||!contact.matches(term,target,Date.now())||
       Math.hypot(target.actor_xyz[0]-3528,target.actor_xyz[2]+4804)>2.5)
''')
    edit('atTerminal(c.position,term.position)','atTerminal(c.position,term.position,.242)')
    edit("      frame(packet)","      contact.observe(packet,e)\n      frame(packet)")
    digest=sha256(new[k].encode()).hexdigest()
    k='batch_adapters1176.mjs'
    edit(pins['mission1192.mjs'],digest)
    for label,a,b in [('forward',old,new),('inverse',new,old)]:
        delta=''.join(''.join(difflib.unified_diff(a[k].splitlines(True),b[k].splitlines(True),'a/'+k,'b/'+k)) for k in pins)
        (root/(label+'.patch')).write_text(delta)
        print(label,sha256(delta.encode()).hexdigest())
    return old,new
if __name__=='__main__':project(Path(sys.argv[1]))
