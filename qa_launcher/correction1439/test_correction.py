"""Synthetic only. Give the unmodified host source directory as the sole argument."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import unittest
from project import callback1439, project, ORIGIN


def sha(s):
    return hashlib.sha256(s.encode("ascii")).hexdigest()


def fixture():
    start = 1700000000000
    common = "|".join(("A766", "W2", "wayfar1163", "22", "1"*32, "2"*64, "3"*64,
                       "4"*32, str(start-10), str(start), str(start+180000)))
    proof = common + "|" + "5"*64 + "|" + "6"*64
    permit = common + "|" + sha(proof)
    out = sha(permit) + "|33|" + str(start+1)
    data = dict(status="ready", actor="22", recipe="wayfar1163", attempt="1"*32,
                generation="2"*64, nonce="4"*32, request_sha=sha(permit), observed_ms=start+50,
                controller="-44", scene="tatooine", case_id="W1-1163", sample_ms=start+30,
                member=True, active=False, selector=None, pending_seconds=-1)
    return {"request.permit": permit, "creation.proof": proof, "setup.used": permit,
            "setup.json": json.dumps(data), "wayfar.out": out, "wayfar.used": sha(out),
            "wayfar.in": sha(out) + "|-44|" + str(start+30) + "|true|null|false|-1"}


class Checks(unittest.TestCase):
    def test_strict(self):
        f = fixture()
        self.assertEqual(len(callback1439(f)), 4)
        for k in ("wayfar.out", "wayfar.used", "wayfar.in"):
            for value in ("", "a"*257, f[k]+"\n", "other"):
                with self.assertRaises(ValueError):
                    callback1439(dict(f, **{k: value}))
            with self.assertRaises(ValueError):
                callback1439({a:b for a,b in f.items() if a != k})
        for field, value in enumerate(("a"*64, "22", "1700000000000", "false", "2011", "true", "731")):
            parts = f["wayfar.in"].split("|")
            parts[field] = value
            with self.assertRaises(ValueError):
                callback1439(dict(f, **{"wayfar.in":"|".join(parts)}))
        for k,v in (("observed_ms",1700000005002), ("generation","7"*64), ("controller","44"),
                    ("active",True), ("sample_ms",1700000000025), ("member",False), ("pending_seconds",0)):
            with self.assertRaises(ValueError):
                callback1439(dict(f, **{"setup.json":json.dumps(dict(json.loads(f["setup.json"]), **{k:v}))}))

    def test_hold(self):
        f = fixture()
        d = json.loads(f["setup.json"])
        d.update(status="hold",reason="wayfar-area")
        f["setup.json"] = json.dumps(d)
        f["wayfar.in"] = f["wayfar.used"] + "|wayfar-area"
        for k in ("wayfar.in", "wayfar.used", "wayfar.out"):
            self.assertEqual(len(callback1439(f)), 4)
            del f[k]
        self.assertEqual(len(callback1439(f)), 4)


@unittest.skipUnless(__name__ == "__main__" and len(sys.argv)>1, "requires explicit source tree")
class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(sys.argv[1]).resolve()
        sys.path.insert(0, str(cls.root))
        cls.modules = project({name+".py":(cls.root/(name+".py")).read_text() for name in
                               ("dearic1335", "wayfar1403", "receipts1398", "exchange1176")})

    def test_projection(self):
        self.assertRaises(ValueError,project,self.modules)
        ns = {}
        exec(self.modules["dearic1335.py"], ns)
        self.assertTrue(set(ORIGIN) <= ns["PUBLIC"])
        self.assertNotIn("dearic-origin-unspecified", ns["PUBLIC"])

    def test_worker(self):
        import fresh_volume
        ns = dict(vars(fresh_volume), json=json, hashlib=hashlib, re=re)
        code = self.modules["exchange1176.py"]
        func = next(n for n in ast.parse(code).body if getattr(n,"name",None)=="channel1176")
        exec(ast.get_source_segment(code,func),ns)
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            f = fixture()
            for leaf,data in f.items():
                path = Path(directory)/leaf
                with open(path,"x") as stream:
                    stream.write(data)
                path.chmod(0o600)
            fd = os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
            try:
                def poll():
                    return ns["channel1176"](fd,1,lambda:1,"poll",f["request.permit"],
                                             f["creation.proof"],lambda leaf,*a:f[leaf])
                _,raw,used=poll()
                self.assertTrue(used)
                self.assertEqual(json.loads(raw),callback1439(f))
                (Path(directory)/"wayfar.in").chmod(0o644)
                self.assertRaises(ValueError,poll)
                (Path(directory)/"wayfar.in").chmod(0o600)
                (Path(directory)/"unrelated").touch()
                self.assertRaises(ValueError,poll)
            finally:
                os.close(fd)

    def test_prior(self):
        import types
        from unittest.mock import patch
        ns = types.ModuleType("receipts1398")
        exec(self.modules["receipts1398.py"],vars(ns))
        w = {}
        with patch.dict(sys.modules,{"receipts1398":ns}):
            exec(self.modules["wayfar1403.py"],w)
        files=callback1439(fixture())
        h=dict(id="W1-1163",tester="W2",recipe="wayfar1163",attempt="1"*32,generation="2"*64,
               authorization_sha="6"*64,expires=1700000180)
        x=types.SimpleNamespace(_ticket=h,_actor="22",_phase="setup",_creation_sha="5"*64,
                 _created=1699999999990,_permit=files["request.permit"],_proof=files["creation.proof"],
                 request_sha=sha(files["request.permit"]),_nonce="4"*32,_start=1700000000000,
                 _end=1700000180000,_call=lambda op,phase:(json.dumps(files),True))
        w.update(NATIVE="3"*64,_ms=lambda:1700000000060)
        task=dict(id=h["id"],scope=h["authorization_sha"],attempt=h["attempt"])
        args=(task,types.SimpleNamespace(quiet=lambda:True,matched_clocks=2),x,None)
        self.assertEqual(w["run"](*args)["prior"]["pending_seconds"],-1)
        self.assertRaises(ValueError,w["run"],*args)
        for reason in ("wayfar-planet-id","wayfar-expired","wayfar-config","wayfar-unmapped"):
            d=json.loads(files["setup.json"])
            files["setup.json"]=json.dumps(dict({k:d[k] for k in ("recipe","actor","attempt",
                "generation","observed_ms","request_sha","nonce")},status="hold",reason=reason))
            x._phase="setup"
            self.assertEqual(w["run"](*args)["issue"],"setup-hold-"+(
                "unknown" if reason=="wayfar-unmapped" else reason))


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
