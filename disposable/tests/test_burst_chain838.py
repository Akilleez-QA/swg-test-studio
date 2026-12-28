"""Synthetic private row builders, shared by the literal C838 lane fixtures."""
from hashlib import sha256
import json
import time
from unittest import TestCase
from burst_chain838 import chain838


def seal(*parts):
    return sha256("|".join(map(str,parts)).encode("ascii")).hexdigest()


def wire(row):
    return json.dumps(row, separators=(",",":"))


def journal838(actors, inside, outside=None, now=None):
    """The same immutable records exist on both actors. No files are written."""
    if now is None:
        now = int(time.time()*1000)
    if type(now) is dict:
        now = now["observed_ms"]
    steps = ("level place-medic place-ally check-in injure-medic-in injure-ally-in ready-in "
             "move-ally check-out injure-medic-out injure-ally-out ready-out").split()
    inputs = inside.split("|")
    pair = prior = seal("B825",inputs[1],inputs[2],2484,4775)
    files = {}
    for i,step in enumerate(steps[:12 if outside else 7]):
        arm = outside if i >= 7 else inside
        end = seal("E838", *arm.split("|")[4:6]) if i >= 7 else "-"
        intent = seal(pair,i,step,prior,end)
        files["step%d.used"%i] = seal(arm)+"|"+intent
        row = dict(index=i, prior=prior, arm_sha=seal(arm),
                   actor=actors[int(i in (2,5,7,10))], observed_ms=now[int(i>=7)] if isinstance(now,tuple) else now,
                   step=step,pair=pair,intent=intent)
        if i in (1,2,7):
            row["arrival"] = [2484.,2.,{1:4775.,2:4785.,7:4795.}[i]]
        if i in (6,11):
            row.update(command="me_hot_ae_1",rank=1,radius=15,max_range=48,distance=10 if i==6 else 20,
                       medic_health=1080,medic_max=1800,ally_health=1080,ally_max=1800,
                       action=900,medic_health_regen=0.,ally_health_regen=0.)
        files["step%d.json"%i] = raw = wire(row)
        prior = seal(raw)
    return files


def fields838(actors, arm, files):
    """Extra kwargs for test_exchange838.emit(lane, phase, **fields838(...))."""
    parts = arm.split("|")
    outside = parts[3] == "outside"
    r = json.loads(files["step11.json" if outside else "step6.json"])
    for k in ("index","arm_sha","actor","observed_ms"):
        del r[k]
    return dict(r,sequence=int(parts[6]),medic=actors[0],ally=actors[1],
                medic_xyz=[2484.,2.,4775.],ally_xyz=[2484.,2.,4795. if outside else 4785.],
                ended=seal("E838", *parts[4:6]) if outside else "-")


class Chain(TestCase):
    def setUp(self):
        self.a=["77","88"]
        self.p=["|".join(["A766","W2","burst400",a,"a"*32,seal("gen"),seal("build"),"ab"[i]*32,
                         "1900000000000","1900000001000","1900000181000",seal("actor",a)])
                for i,a in enumerate(self.a)]
        self.last=dict(actors=self.a, permits=list(map(seal,self.p)),pins=[])
        self.setup=[wire(dict(status="ready",actor=a,observed_ms=1900000001050,paired=True)) for a in self.a]
        self.end=[wire(dict(status="ready",actor=a,observed_ms=1900000001300)) for a in self.a]
        def arm(name,records,n):
            return "|".join(["B838",*self.last["permits"],name,*map(seal,records),str(n),seal("peer",n)])
        self.inside=arm("inside",self.setup,0x40000020)
        self.outside=arm("outside",self.end,0x40000040)
        self.files=journal838(self.a,self.inside,self.outside,(1900000001100,1900000001400))
        self.leaves=list(self.files)
        self.pins=[seal(v) for v in self.files.values()]

    def run_chain(self,i,n,phase="inside",ready=False,old=0,publish=False,alter=None):
        files={k:self.files[k] for k in self.leaves[:n]}
        def receipt(arm):
            return wire(dict(fields838(self.a,arm,self.files),actor=self.a[i],status="ready",
                arm_sha=seal(arm),peer_sha=arm.split("|")[-1],
                observed_ms=1900000001200 if arm==self.inside else 1900000001500))
        later=phase in ("outside","goout","endout")
        arm=self.outside if later else self.inside
        prior={"setup.json":self.setup[i]}
        if later:
            prior.update({"inside.arm":self.inside,"inside.used":self.inside,
                         "inside.json":receipt(self.inside),"endin.json":self.end[i]})
        if phase not in ("inside","outside"):
            key="outside" if later else "inside"
            prior.update({key+".arm":arm,key+".used":arm,key+".json":receipt(arm)})
            arm=None
        elif not publish:
            files.update({phase+".arm":arm,phase+".used":arm})
            if ready:
                files[phase+".json"]=receipt(arm)
        files.update(prior)
        if alter:
            alter(files)
        def incoming(key, expected=None):
            raw=files.get(key)
            if expected is not None and expected!=raw:
                raise ValueError()
            return raw
        names,pins=chain838(set(files),phase,i,self.p[i],arm,prior,dict(self.last,pins=self.pins[:old]),
                            files.__getitem__,incoming)
        self.assertEqual(names,set(self.leaves[:n]))
        return pins

    def test_every_pending_prefix_and_exact_full_markers(self):
        for role in range(2):
            for n in range(15):
                pins=self.run_chain(role,n,old=max(0,n-1))
                self.assertEqual(pins,self.pins[:n])
            self.assertEqual(self.run_chain(role,14,ready=True),self.pins[:14])
            self.assertEqual(self.run_chain(role,14,"endin",old=14),self.pins[:14])
            self.assertEqual(self.run_chain(role,14,"outside",old=14,publish=True),self.pins[:14])
            for n in range(14,25):
                pins=self.run_chain(role,n,"outside",old=max(14,n-1))
                self.assertEqual(pins,self.pins[:n])
            self.assertEqual(self.run_chain(role,24,"outside",ready=True,old=14),self.pins)
            self.assertEqual(self.run_chain(role,24,"endout",old=24),self.pins)
        self.assertEqual(self.run_chain(0,14,"goin",old=14),self.pins[:14])
        self.assertEqual(self.run_chain(0,24,"goout",old=24),self.pins)

    def test_no_missing_or_extra_stage(self):
        for n in range(14):
            self.assertRaises(ValueError,self.run_chain,0,n,ready=True)
        for n in range(14,24):
            self.assertRaises(ValueError,self.run_chain,1,n,"outside",True,14)
        for bad in ["step0.arm","step01.json","step12.used","step3.json","step6.used"]:
            self.assertRaises(ValueError,self.run_chain,0,3,alter=lambda f:f.update({bad:"unexpected"}))
        self.assertRaises(ValueError,self.run_chain,0,15)
        self.assertRaises(ValueError,self.run_chain,0,15,"outside",old=14,publish=True)
        self.assertRaises(ValueError,self.run_chain,1,14,"goin",old=14)

    def test_pair_commitments_and_unchanged_prefix(self):
        self.assertRaises(ValueError,self.run_chain,0,11,old=12)
        self.assertRaises(ValueError,self.run_chain,1,14,"outside",old=13)
        self.assertRaises(ValueError,self.run_chain,1,7,alter=lambda f:f.update({"step3.used":f["step2.used"]}))
        self.assertRaises(ValueError,self.run_chain,0,2,old=2,alter=lambda f:f.update(
            {"step0.json":f["step0.json"].replace("1100","1101")}))
        self.last["permits"].reverse()
        self.assertRaises(ValueError,self.run_chain,1,14)

    def test_row_semantics_and_marker_consistency(self):
        for leaf,change in [
                ("step0.json",dict(step="other")),("step1.json",dict(arrival=[2484,2,4795])),
                ("step2.json",dict(actor="77")),("step4.json",dict(arm_sha=seal("other"))),
                ("step5.json",dict(prior="")),("step6.json",dict(command="other")),
                ("step6.json",dict(rank=True)),("step6.json",dict(action=674)),
                ("step6.json",dict(unexpected=1)),("step6.json",dict(observed_ms=1900000000000)),
                ("inside.json",dict(medic="88")),("inside.json",dict(medic_health=1081)),
                ("inside.json",dict(ended=seal("other"))),("inside.json",dict(prior=seal("other"))),
                ("inside.json",dict(step="ready-out"))]:
            with self.subTest(leaf=leaf,change=change):
                self.assertRaises(ValueError,self.run_chain,1,14,ready=True,alter=lambda f:f.update(
                    {leaf:wire(dict(json.loads(f[leaf]),**change))}))
        self.assertRaises(ValueError,self.run_chain,0,14,alter=lambda f:f.update(
            {"step6.json":f["step6.json"].replace('"rank":1','"rank":1,"rank":1')}))
        self.assertRaises(ValueError,self.run_chain,1,24,"outside",True,14,
                          alter=lambda f:f.update({"step7.used":f["step1.used"]}))

    def test_self_contained_child_syntax(self):
        import ast
        import inspect
        source=inspect.getsource(chain838)
        ast.parse(source,feature_version=(3,6))
