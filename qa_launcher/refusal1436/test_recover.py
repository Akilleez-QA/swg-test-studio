"""Synthetic host, using exclusive local intents, no sockets or sign-in."""
import json,sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
from recover import build
source=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(source))
import fresh_create as host
exec(compile(build(source)['fresh_create.py'],'fresh_create.py','exec'),host.__dict__)
collision=dict(status="rejected",reason="creation-refused",refusal="name-in-use")
ticket=dict(id="Controller-P13-367",tester="W3",recipe="entertainer367",
            expires=int(time.time())+150,slot="slot",attempt="synthetic")
def run(values,expected,guards=True):
    log=[]
    hits=[]
    def invoke(_,data):
        log.append(data)
        if values[len(log)-1]=="ok":
            return dict(status="created",characterId="111",verified=True,created_ms=int(time.time()*1000))
        return values[len(log)-1]
    def renew():
        if not guards:raise ValueError()
    with tempfile.TemporaryDirectory() as tmp,patch.object(host,"_ticket"),patch.object(host,"_invoke",invoke):
        d=Path(tmp).resolve()
        out=host.create(ticket,d,None,renew=renew,collisions=hits)
        assert out["status"]==expected and len(log)==len(values),out
        assert len({r['username'] for r in log})==1 and len({r['name'] for r in log})==len(log)
        assert all(r["ticket"]==ticket for r in log)
        assert len(hits)==values.count(collision)
        assert host.create(ticket,d,None,renew=renew,collisions=[])["reason"]=="slot-exists"
        assert (d/"slot.json").exists()==(expected=="created")
        if expected=="created":host.parity.profile_set(d,("slot",))
run(["ok"],"created")
run([collision,"ok"],"created")
run([collision,collision,"ok"],"created")
run([collision]*3,"rejected")
run([collision],"uncertain",False)
run([collision,dict(status="uncertain",reason="timeout")],"uncertain")
run([collision,dict(status="blocked",reason="account-not-empty")],"blocked")
run([dict(collision,extra=True)],"uncertain")
for _,_,v in json.loads(Path(__file__).with_name("labels.json").read_text())+[['','','creation-refused-other']]:
    if v!="name-in-use":run([dict(collision,refusal=v)],"rejected")
print("Bounded name recovery, all terminal labels, empty roster refusal, uncertainty and replay checks passed")
