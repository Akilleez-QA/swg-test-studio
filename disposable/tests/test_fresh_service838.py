"""Synthetic operator projection of the signed W2 forward. No service or client."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from swg_test_studio import pull_realm as service
pins=json.loads(Path(__file__).with_name("forward838.json").read_text(encoding="utf-8"))
source="Controller-iter14-maintenance"
maintenance="Controller-iter15-maintenance"
static=pins["static"]
import build838 as fresh_build
import service838 as op
from swg_test_studio.pull_board import fingerprint, pinned


class Projection838(TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory())).resolve()

    def write(self,name,value):
        p=self.root/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(value),encoding="utf-8")
        return pinned(self.root,name)

    def sample(self,*,stop=None,meta=None):
        attempt="a"*32
        base="evidence/"+attempt+"/"
        instance=fingerprint("synthetic service")
        stamp="2027-02-05T13:00:00Z"
        gen=fingerprint([instance,stamp])
        target=dict(realm="swg",endpoint=service.ENDPOINT,build=static["build"],setup=static["setup"],scenes=pins["scenes"])
        approval=dict(id=maintenance,operator="W2",target=target,
                      files={"manifest.json":{"sha256":pins["manifest"]},"bindings.json":{"sha256":pins["bindings"]}})
        plan=dict(generation=pins["previous"],kind="maintenance",target=target,designated="W2",
                  approval=self.write("approvals/request.json",approval))
        source=fingerprint("synthetic prior readback")
        retained=dict(epoch=13,source=source)
        carry=dict(approval=fingerprint(approval),scope=fingerprint(plan),attempt=attempt,
                   retained=retained,prior=source,group=fingerprint("prior group"))
        image=dict(static,generation=gen)
        image.update(meta or {})
        capture=dict(player_utility=image["player_utility"],manifest=self.write(base+"observed.json",image))
        ended=dict(predecessor=pins["previous"],normal_stop=True,old_processes_ended=True,
                   stopped=14,failed_generation=None)
        ended.update(stop or {})
        doc=dict(target,id=maintenance,attempt=attempt,tester="W2",instance=instance,started_utc=stamp,
                 generation=gen,observed=15,verified_target=True,rollback_available=True,qa194=capture,
                 c838=ended,common838=pins["target"],**{k:True for k in service.HEALTH})
        report=dict(outcome="pass",evidence=self.write(base+"after.json",doc))
        proof=dict(maintenance=maintenance,instance=instance,generation=gen,predecessor=pins["previous"],
                   epoch=14,inverse=False,measurement=fingerprint(image),marker=fingerprint(capture),
                   installed=image["player_utility"],jedi501=image["jedi501"],combat_base=image["combat_base"],
                   auto766=image["auto766"],manifest=pins["manifest"],bindings=pins["bindings"],
                   approval=carry["approval"],release_verified=False)
        review=dict(attempt=attempt,prior_generation=pins["previous"],generation=gen,old_processes_ended=True,
                    source=source,prior_group=carry["group"],group=fingerprint("current group"),inverse=False,
                    release_verified=False,review=fingerprint(proof),retained=fingerprint(retained))
        job=dict(id=maintenance,plan=plan,baseline=target,status="collected",attempt=attempt,
                 tester="W2",epoch=13,started=10,report=report,report_sha256=fingerprint(report),
                 service_check=dict(observed=12),carry838=carry,review838=review)
        current=dict(target,generation=gen,instance=instance)
        self.expected=dict(recipes=["burst400","cache68imperial","cache68rebel","jedi89"],marker=proof["marker"],player=static["player_utility"],member=static["auto766"])
        return dict(realm=current,jobs={maintenance:job},epoch=14,instance=instance,now=16)

    def test_forward_only(self):
        self.assertEqual((op.MAINTENANCE,op.PREVIOUS),(maintenance,pins["previous"]))
        self.assertEqual((fresh_build.SEALED,fresh_build.BINDINGS,fresh_build.STATIC_SHA),
                         (pins["manifest"],pins["bindings"],fingerprint(static)))
        state=self.sample()
        self.assertEqual(op.accepted(self.root,state),self.expected)
        j=state["jobs"][maintenance]
        for record,fields in ((j,dict(status="submitted",tester="W3",report_sha256="f"*64)),
                              (j["review838"],dict(inverse=True,old_processes_ended=False,review="0"*64)),
                              (j["carry838"],dict(prior="e"*64,scope="2"*64)),
                              (state,dict(epoch=13,jobs={source:j})),
                              (state["realm"],dict(generation=pins["previous"]))):
            for k,v in fields.items():
                with self.subTest(key=k),patch.dict(record,{k:v}):
                    self.assertRaises(ValueError,op.accepted,self.root,state)

    def test_invalid_stop_or_mixed_readback(self):
        for change in (dict(normal_stop=False),dict(old_processes_ended=False),dict(stopped=16),
                       dict(predecessor=fingerprint("older start")),dict(failed_generation="7"*64)):
            self.assertRaises(ValueError,op.accepted,self.root,self.sample(stop=change))
        for change in (dict(auto766=pins["old_member"]),dict(player_utility=pins["old_player"]),
                       dict(generation=pins["previous"]),dict(extra=True),dict(combat_base=pins["old_hit"]),
                       dict(healing=pins["old_healing"]),dict(base_player=pins["old_base"])):
            self.assertRaises(ValueError,op.accepted,self.root,self.sample(meta=change))
