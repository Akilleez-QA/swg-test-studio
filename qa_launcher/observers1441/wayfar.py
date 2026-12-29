"""Compose only in memory. Keep the host native placeholder and unrelated worker edits intact."""
from pathlib import Path
from hashlib import sha256
H=Path(__file__).resolve().parent
def sha(b):return sha256(b).hexdigest()
def changes(base,old):
    assert __debug__ and sha(base)=='0902fe14a1b468299eb2575f16471dc8ef80dbb24089e43f27c2c4f3eb74b7e2'
    assert sha(old)=='28c2a2bdd31fd19299ba1267d6ca39affd2364303495a73bf5fdaccac72aff1d'
    s=old.decode()
    head=s[:s.index('        obj_id planet=holiday.')]
    snap=s[s.index('        obj_id marker=w1394Marker();'):s.index('            && "tatooine".equals(getCurrentSceneName()) && jedi577Ordinary(self)==null\n            && java.util.Arrays')]
    snap+='            && "tatooine".equals(getCurrentSceneName()) && self.equals(getSelf()),"wayfar-drift");'
    fields=s[s.index('        String fields='):s.index('        a766Ready(self,run,fields);')]+ '        a766Ready(self,run,fields);'
    h=base.decode()
    writer=h[h.index('        try(java.nio.channels.FileChannel f=',h.index('private static void a766Once')):h.index('    private static void a766Fresh(')]
    writer=writer.replace('"result.json".equals(name)?m915ResultRead(dir):','')
    new=head+(H/'callback.inc').read_text().replace('@@SNAPSHOT@@','\n'.join('        '+l for l in snap.splitlines())).replace('@@FIELDS@@',fields)
    new+='''    private static void w1439Write(String id,String name,String value) throws Exception {
        java.nio.file.Path dir=a766Dir(id);
        jedi501Require(("wayfar.out".equals(name)||"wayfar.used".equals(name)||"wayfar.in".equals(name))
            && value.length()<=256 && value.matches("[a-z0-9|-]+"),"wayfar-record");
'''+writer
    case=b'case "wayfar1163":w1394Once(self,r);break;'
    route=b'case "wayfar1163":if("start".equals(phase))w1394Once(self,r);else w1439Return(self,r);break;'
    seam=b'    public int dearic1335Probe(obj_id self,dictionary data) throws InterruptedException {'
    proxy=b'    public int wayfar1439Probe(obj_id self,dictionary data) throws InterruptedException {\r\n        return script.player.player_utility.w1439Planet(self,data);\r\n    }\r\n'
    return [(old,new.encode()),(case,route)],[(seam,proxy+seam)]
def adapt(auto,planet,base,old,reverse=False):
    def apply(b,edits):
        for a,c in edits:
            if reverse:a,c=c,a
            if b.count(a)!=1 or (len(c)>len(a) and c in b):raise ValueError('host seam')
            b=b.replace(a,c)
        return b
    if not reverse and (b'w1439' in auto or b'wayfar1439Probe' in planet):raise ValueError('already present')
    a,p=changes(base,old)
    return apply(auto,a),apply(planet,p)
