import importlib.util
import json,os,sys,tempfile,unittest,time
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
HERE=Path(__file__).resolve().parent
@unittest.skipUnless(importlib.util.find_spec("fresh_volume") is not None,"requires C1210 host")
class Inputs(unittest.TestCase):
 def setUp(self):
    sys.path.insert(0,str(HERE))
    self.addCleanup(sys.path.remove,str(HERE))
    from qa_launcher import current as c
    self.c=c
    home=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
    self.enterContext(patch.object(c.pwd,'getpwuid',return_value=SimpleNamespace(pw_dir=str(home))))
    self.enterContext(patch.object(c.parity,"runtime",return_value="node"))
    self.enterContext(patch.object(c.parity,"HASHES",{"lib.js":c.sha(b"client")}))
    self.enterContext(patch.dict(os.environ,{},clear=True))
    lib=home/"SWGProjects/swg-web-client"
    lib.mkdir(parents=True)
    (lib/"lib.js").write_bytes(b"client")
    self.root=home/"board"
    (self.root/"evidence").mkdir(parents=True)
    self.gen=c.fingerprint(["instance","started"])
    self.d=home/".swg-test-studio"/"qa220"/(self.gen+".json")
    self.d.parent.parent.mkdir(mode=0o700)
    self.d.parent.mkdir(mode=0o700)
    self.d.write_text(json.dumps(dict(dev=1,ino=2,uid=0,cwd="/game",generation=self.gen)))
    self.d.chmod(0o600)
 def test_roles(self):
    dirs=[]
    for role in ("W1","W3","W8","W3"):
        os.environ.clear()
        self.c.inputs(self.root,role,self.gen)
        self.assertEqual(str(self.d),os.environ["SWG_QA220_VOLUME"])
        if role!="W1":dirs.append(os.environ["SWG_C1212_WORK"])
    self.assertEqual(dirs[0],dirs[2])
    self.assertNotEqual(*dirs[:2])
 def test_stale(self):
    os.environ["SWG_QA220_VOLUME"]="/unknown"
    with self.assertRaises(ValueError):self.c.inputs(self.root,"W3",self.gen)
    os.environ.clear()
    self.d.write_text(self.d.read_text().replace(self.gen,"0"*64))
    with self.assertRaises(ValueError):self.c.inputs(self.root,"W8",self.gen)
 def test_health(self):
    c=self.c
    report={"outcome":"pass"}
    data=dict.fromkeys(c.realm.BASE,"same")
    now=int(time.time())
    data.update(generation=self.gen,observed=now,instance="instance")
    f=self.root/"evidence"/"health"
    f.write_text(json.dumps(dict(data,started_utc="started",**dict.fromkeys(c.realm.HEALTH,True))))
    data["receipt"]=dict(path="evidence/health",sha256=c.sha(f.read_bytes()))
    state=dict(now=now,instance="instance",realm=data,jobs={"Controller-iter27-maintenance":dict(report=report,report_sha256=c.fingerprint(report))})
    args=self.root,state,self.gen,c.fingerprint(report)
    c.health(*args)
    import beta264,phase1210,managed
    from contextlib import redirect_stdout
    import io
    for role in ("W1","W3","W8"):
        os.environ.clear()
        with patch.object(beta264,"snapshot",return_value=state), patch.object(
             phase1210.a,"GEN",self.gen),patch.object(phase1210.a,"REPORT",args[-1]),patch.object(
             managed,"select",return_value=(role,Path("/synthetic"))),patch.object(
             sys,"argv",["managed.py",str(self.root),"ready"]),redirect_stdout(io.StringIO()) as out:
            managed.main()
            self.assertIn(role+" M27 service inputs verified",out.getvalue())
    import recovery
    original=recovery.private_dir
    def denied(path,create=False):
        if create:raise PermissionError("private location")
        return original(path,create)
    with patch.object(beta264,"snapshot",return_value=state),patch.object(
         phase1210.a,"GEN",self.gen),patch.object(phase1210.a,"REPORT",args[-1]),patch.object(
         recovery,"private_dir",side_effect=denied):
        with self.assertRaisesRegex(SystemExit,"private work directory.*approved local application") as result:
            c.prepare((self.root,"W8",Path("/synthetic")))
        self.assertNotIn("private location",str(result.exception))
    with patch.object(time,"time",return_value=now+900):
        self.assertRaises(ValueError,c.health,*args)
    f.write_text("{}")
    self.assertRaises(ValueError,c.health,*args)
