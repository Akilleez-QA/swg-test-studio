"""Local temporary POSIX channel, synthetic creation, receipts and caller."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import fresh_exchange as x
from fresh_requirements import requirements
from swg_test_studio.pull_board import fingerprint


class FreshExchange(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.target = dict(cwd=str(self.root), uid=os.geteuid(), dev=self.root.stat().st_dev,
                           ino=self.root.stat().st_ino, generation="a"*64)
        self.guard = Mock(return_value=True)
        self.respond = None
        self.channel = SimpleNamespace(PIPE=subprocess.PIPE, DEVNULL=subprocess.DEVNULL, run=self.child)
        for p in (patch.object(x.volume220, "_descriptor", return_value=self.target),
                  patch.object(x.volume220, "subprocess", self.channel),
                  patch.dict(os.environ, DOCKER_CONTEXT=x._CONTEXT, DOCKER_HOST="")):
            p.start()
            self.addCleanup(p.stop)
        self.inputs()

    def inputs(self, case="Controller-P03-727", actor="222"):
        r = requirements(case, {})
        self.t = dict(board=str(self.root/"board"), id=case, slot="qa01", tester=r["tester"],
                      attempt="1"*32, generation=self.target["generation"], build=x.NATIVE, setup="2"*64,
                      expires=int(x.time.time())+420, profession=r["setup"]["profession"],
                      authorization_sha="3"*64, recipe=r["recipe"])
        self.p = dict(username="qa"+"4"*13, characterId=actor, scene="tatooine")
        self.b = dict(status="created", slot=self.t["slot"], attempt=self.t["attempt"],
                      profile=fingerprint(self.p), actor="actor_"+fingerprint(["object",actor]),
                      account="account_"+fingerprint(["user",self.p["username"]]), roster_confirmed=True,
                      created_ms=x._ms()-200, creation_receipt_sha="5"*64)
        self.folder = self.root/"studioAuto766"/actor
        self.args = self.t,self.p,self.b,self.guard
        self.ex = x.Exchange(*self.args)

    def child(self, args, *, input, stdout, stderr, timeout):
        self.assertEqual(args, x._COMMAND)
        self.assertNotIn(self.p["username"].encode(), input)
        child = subprocess.run([sys.executable,"-B","-I","-S","-"], cwd=self.root, input=input,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        if child.returncode == 0 and self.respond:
            self.respond()
        return child

    def write(self, name, content):
        path = self.folder/name
        with path.open("x",encoding="ascii") as f:
            f.write(content)
        path.chmod(0o600)

    def receipt(self, phase="setup", patch_fields=None, held=False, marker=None, suffix=""):
        wire = self.folder/"request.permit"
        permit = wire.read_text()
        source = permit if phase == "setup" else (self.folder/(phase+".arm")).read_text()
        self.write(phase+".used",source if marker is None else marker)
        r = dict(status="ready",recipe=self.t["recipe"],actor=self.p["characterId"],
                 attempt=self.t["attempt"], generation=self.t["generation"], nonce=permit.split("|")[7],
                 request_sha=sha256(wire.read_bytes()).hexdigest(),observed_ms=x._ms())
        if held:
            r.update(status="hold", reason="ineligible")
        elif r["recipe"] == "medic727":
            r.update(cleanModifiers=True, noSickness=True, cooldownReady=True, uncontended=True,
                     level=26, health=4110, max_health=4110, action=3400 if phase=="setup" else 2200,
                     max_action=3400, health_regen=0 if phase=="cast" else 1.5,
                     action_regen=0.0 if phase=="cast" else 2.3, profession="medic_1a",
                     command="me_reckless_stimulation_1", expertise="expertise_me_reckless_stimulation_1")
        elif r["recipe"] == "palace77":
            r.update(x=-5870.891, y=90.102, z=-6204.991, scene="tatooine", parent="0", posture=0,
                     theme_park_jabba=False, space_access_jabba=False)
        elif r["recipe"] == "scout1002":
            r.update(item="678", bag="321", key="armor_scouttrooper_gloves_camo_04_01", level=90,
                     alignment=-615855020,pvp_type=1,pending=True,no_trade=True)
        else:
            r.update(level=24,site664=[0,-4883,-5028,11.0,11.0,0.0],weapon="501",npc="502",
                     learned=["fs_flurry_1","fs_dm_1"],legalNpc=True,weaponReady=True,inRange=True,
                     lineOfSight=True,isolatedCone=True,inStance=False,distance=3.0,weaponMin=145,
                     weaponMax=300,mitigation=0.5,npcHealth=50000,actorHealth=8000,
                     damage=2 if phase=="bonus" else 0, sweep=2 if phase=="bonus" else 0,
                     critical=1 if phase=="bonus" else 0)
        r.update(patch_fields or {})
        self.write(phase+".json",json.dumps(r)+suffix)
        return r

    def gate(self):
        return dict(actor=self.p["characterId"], attempt=self.t["attempt"], scope=self.t["authorization_sha"],
                    generation=self.t["generation"], command="me_reckless_stimulation_1", life=1,
                    sequence=0x40000001, health=4110, maxHealth=4110, action=3400, maxAction=3400,
                    revision=21,maxRevision=37)

    def ready(self):
        self.ex.arm()
        row = self.receipt()
        self.assertEqual(self.ex.setup(),row)

    def reply_once(self, phase, changes=None):
        def go():
            self.respond = None
            self.receipt(phase,changes)
        self.respond = go

    def test_arm_once_pending_setup_and_verified_cast(self):
        digest = self.ex.arm()
        self.assertEqual({p.name for p in self.folder.iterdir()}, {"creation.proof","request.permit"})
        for directory in (self.folder.parent, self.folder):
            self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
        permit, proof = self.folder/"request.permit", self.folder/"creation.proof"
        self.assertEqual(permit.stat().st_mode & 0o777, 0o600)
        self.assertEqual(digest,sha256(permit.read_bytes()).hexdigest())
        fields = permit.read_text().split("|")
        self.assertEqual(fields[:7], ["A766","W3","medic727","222","1"*32,"a"*64,x.NATIVE])
        self.assertEqual(int(fields[10])-int(fields[9]),180000)
        self.assertEqual(int(fields[8]),self.b["created_ms"])
        self.assertEqual(fields[11],sha256(proof.read_bytes()).hexdigest())
        self.assertEqual(proof.read_text().split("|"), fields[:11]+["5"*64,"3"*64])
        self.assertRaises(ValueError,self.ex.arm)
        self.reply_once("setup")
        self.assertEqual(self.ex.setup()["action"],3400)
        self.reply_once("cast")
        r = self.ex.cast(self.gate())
        self.assertEqual(r["action"],2200)
        self.assertIsNone(self.ex.hold)
        self.assertEqual((self.folder/"cast.arm").read_text(),
                         "|".join(["A766",digest,fields[7],sha256((self.folder/"setup.json").read_bytes()).hexdigest()]))
        self.assertEqual(self.ex.cast_sha,sha256((self.folder/"cast.json").read_bytes()).hexdigest())
        self.assertRaises(ValueError,self.ex.cast,self.gate())
        self.assertRaises(ValueError,x.Exchange(*self.args).arm)

    def test_wrong_profile_actor_timestamp_or_ticket(self):
        for changes in (dict(profile="d"*64),dict(actor="actor_"+"0"*64),dict(account="b"*64),
                        dict(roster_confirmed=1),dict(created_ms=x._ms()-120005),dict(created_ms=x._ms()+8000),
                        dict(attempt="8"*32),dict(creation_receipt_sha=self.t["authorization_sha"])):
            self.assertRaises(ValueError,x.Exchange,self.t,self.p,dict(self.b,**changes),self.guard)
        for changes in (dict(build="c"*64),dict(slot="iota"),dict(recipe="scout1002"),dict(expires=0)):
            self.assertRaises(ValueError,x.Exchange,dict(self.t,**changes),self.p,self.b,self.guard)
        self.assertRaises(ValueError,x.Exchange,self.t,dict(self.p,characterId="../"),self.b,self.guard)
        self.assertFalse(self.folder.parent.exists())

    def test_mismatch_replacement_and_guard(self):
        self.guard.return_value=False
        self.assertRaises(ValueError,self.ex.arm)
        self.assertFalse(self.folder.exists())
        self.guard.return_value=True
        self.inputs()
        self.ex.arm()
        self.receipt()
        self.folder.rename(self.folder.parent/"held")
        self.folder.symlink_to("held")
        self.assertRaises(ValueError,self.ex.setup)
        self.inputs(actor="333")
        self.ex.arm()
        self.target["ino"] += 1
        self.assertRaises(ValueError,self.ex.setup)

    def test_terminal_hold_and_no_cast(self):
        self.ex.arm()
        row = self.receipt(held=True)
        self.assertEqual(self.ex.setup(),row)
        self.assertEqual(self.ex.hold,"setup-hold-unknown")
        self.assertRaises(ValueError,self.ex.cast,self.gate())
        self.assertFalse((self.folder/"cast.arm").exists())

    def test_incomplete_preflight_and_spent_setup_are_distinct(self):
        for actor,consumed in (("333",False),("334",True)):
            self.inputs(actor=actor)
            self.ex.arm()
            if consumed:
                self.write("setup.used",(self.folder/"request.permit").read_text())
            with patch.object(x.time,"sleep",side_effect=TimeoutError):
                self.assertRaises(TimeoutError,self.ex.setup)
            self.assertEqual(self.ex.hold,"setup-consumed-result-unknown" if consumed
                             else "setup-preflight-unknown")
            self.assertIsNone(self.ex.setup_sha)
            self.assertRaises(ValueError,self.ex.setup)

    def test_only_exact_server_hold_categories_are_public(self):
        for i,reason in enumerate(("ordinary-inactive","pool-modifier","custom-private-3132")):
            self.inputs(actor=str(380+i))
            self.ex.arm()
            self.receipt(held=True,patch_fields=dict(reason=reason))
            self.assertEqual(self.ex.setup()["status"],"hold")
            self.assertEqual(self.ex.hold,"setup-hold-"+(reason if i<2 else "unknown"))

    def test_jedi_setup_refusal_is_bound_to_phase_and_recipe(self):
        jedi="Controller-P02-89"
        for i,(case,reason,summary) in enumerate((
                (jedi,"jedi-start-working03","jedi-start-working03"),
                (jedi,"jedi-jedi-level-skill02","jedi-jedi-level-skill02"),
                (jedi,"jedi-target-strike","jedi-target-strike"),
                (jedi,"jedi-arriving-focus-command","jedi-arriving-focus-command"),
                (jedi,"jedi-arriving-focus-toggle","jedi-arriving-focus-toggle"),
                (jedi,"jedi-start-focus-toggle","unknown"),
                ("Controller-P03-727","jedi-arriving-focus-command","unknown"),
                (jedi,"jedi-arm-strike","unknown"),
                (jedi,"jedi-start-unknown","unknown"),
                ("Controller-P03-727","jedi-start-novice","unknown"))):
            self.inputs(case,actor=str(731+i))
            self.ex.arm()
            self.receipt(held=True,patch_fields=dict(reason=reason))
            self.assertEqual(self.ex.setup()["status"],"hold")
            self.assertEqual(self.ex.hold,"setup-hold-"+summary)
            self.assertRaises(ValueError,self.ex.setup)
        for i,(reason,summary) in enumerate((("jedi-arm-buff","jedi-arm-buff"),("jedi-start-buff","unknown"))):
            self.inputs(jedi,actor=str(741+i))
            self.ready()
            row={k:self.ex._setup[k] for k in x._ENVELOPE}
            row.update(status="hold",reason=reason)
            self.write("bonus.json",json.dumps(row))
            self.assertEqual(self.ex.bonus("7"*64),row)
            self.assertEqual(self.ex.hold,"bonus-hold-"+summary)
            self.assertFalse((self.folder/"bonus.arm").exists())

    def test_terminal_hold_before_arming_cannot_publish_or_substitute_success(self):
        for i,case in enumerate(("Controller-P03-727","Controller-P02-89","Controller-P01-77")):
            self.inputs(case,actor=str(440+i))
            self.ready()
            stage=("cast","bonus","read.1")[i]
            reason=("relogin","permit-drift","read-actor")[i]
            row={k:self.ex._setup[k] for k in x._ENVELOPE}
            row.update(status="hold",reason=reason)
            self.write(stage+".json",json.dumps(row))
            action=(self.ex.cast,self.ex.bonus,self.ex.self)[i]
            arg=(self.gate(),"7"*64,1)[i]
            self.assertEqual(action(arg),row)
            self.assertEqual(self.ex.hold,stage.split(".")[0]+"-hold-"+reason)
            self.assertFalse((self.folder/(stage+".arm")).exists())
            self.assertRaises(ValueError,action,arg)
        self.inputs(actor="473")
        self.ready()
        self.write("cast.json",json.dumps(dict(self.ex._setup,action=2200,action_regen=0,health_regen=0)))
        self.assertRaises(ValueError,self.ex.cast,self.gate())
        self.assertEqual(self.ex.hold,"cast-receipt-unverified")
        self.assertFalse((self.folder/"cast.arm").exists())
        self.assertIsNone(self.ex.cast_sha)

    def test_consumed_marker_required_for_arm_success(self):
        self.ready()
        def invalid():
            self.respond=None
            self.receipt("cast")
            (self.folder/"cast.used").unlink()
        self.respond=invalid
        self.assertRaises(ValueError,self.ex.cast,self.gate())
        self.assertEqual(self.ex.hold,"cast-receipt-unverified")
        self.assertIsNone(self.ex.cast_sha)

    def test_reject_predecessor_generations_before_publish(self):
        for old in x._PREDECESSORS:
            self.assertRaises(ValueError,x.Exchange,dict(self.t,generation=old),self.p,self.b,self.guard)
        self.assertFalse(self.folder.parent.exists())

    def test_conflict_in_response_or_used_marker(self):
        for i,fields in enumerate((dict(nonce="9"*32),dict(actor="100"),dict(request_sha="d"*64),
                                   dict(health=4110.0),dict(observed_ms=0),dict(extra=9),
                                   dict(cleanModifiers=False),dict(action_regen=-0.1),
                                   dict(command="me_reckless_stimulation_2"),dict(level=True))):
            self.inputs(actor=str(300+i))
            self.ex.arm()
            self.receipt(patch_fields=fields)
            self.assertRaises(ValueError,self.ex.setup)
        self.inputs(actor="400")
        self.ex.arm()
        self.receipt(marker="other")
        self.assertRaises(ValueError,self.ex.setup)
        self.inputs(actor="401")
        self.ex.arm()
        self.receipt(suffix="\n")
        self.assertRaises(ValueError,self.ex.setup)

    def test_duplicate_and_unsafe_permissions(self):
        self.ex.arm()
        self.receipt()
        p = self.folder/"setup.json"
        p.write_text(p.read_text()[:-1]+',"level":26}')
        self.assertRaises(ValueError,self.ex.setup)
        self.inputs(actor="333")
        self.ex.arm()
        self.receipt()
        (self.folder/"setup.used").chmod(0o644)
        self.assertRaises(ValueError,self.ex.setup)

    def test_foreign_gate_or_modified_setup_cannot_arm(self):
        for i, fields in enumerate((dict(actor="901"),dict(sequence=1),dict(health=4100),
                                    dict(scope="6"*64),dict(revision=True),dict(life=0))):
            self.inputs(actor=str(450+i))
            self.ready()
            self.assertRaises(ValueError,self.ex.cast,dict(self.gate(),**fields))
            self.assertFalse((self.folder/"cast.arm").exists())
        self.inputs(actor="700")
        self.ready()
        (self.folder/"setup.json").write_text("{}")
        self.assertRaises(ValueError,self.ex.cast,self.gate())
        self.assertFalse((self.folder/"cast.arm").exists())

    def test_no_regen_or_drift_or_reissue(self):
        for i, fields in enumerate((dict(health_regen=1),dict(action=2400),dict(max_health=4111,health=4111))):
            self.inputs(actor=str(750+i))
            self.ready()
            self.reply_once("cast", fields)
            self.assertRaises(ValueError,self.ex.cast,self.gate())
            self.assertRaises(ValueError,self.ex.cast,self.gate())

    def test_other_recipes_no_medic_call(self):
        for n, case in enumerate(("Controller-P01-77","W3-1002-scout","Controller-P02-89")):
            self.inputs(case,str(800+n))
            self.ready()
            self.assertRaises(ValueError,self.ex.cast,self.gate())
        self.reply_once("bonus")
        self.assertEqual(self.ex.binding(),(self.t,self.target))
        self.assertEqual(self.ex.bonus("7"*64)["critical"],1)
        self.assertEqual(self.ex.binding(),(self.t,self.target))
        self.assertEqual((self.folder/"bonus.arm").read_text().split("|")[-1],"7"*64)
        self.assertRaises(ValueError,self.ex.bonus,"7"*64)


    def test_palace_only_ordered_self_then_end(self):
        self.inputs("Controller-P01-77")
        self.ready()
        self.assertRaises(ValueError,self.ex.self,2)
        def reading(n,changed=False):
            self.respond=None
            arm = (self.folder/f"read.{n}.arm").read_bytes()
            self.assertTrue(arm.endswith(("|"+str(n)).encode()))
            setup=json.loads((self.folder/"setup.json").read_text())
            row={k:setup[k] for k in x._ENVELOPE}
            row.update(index=n,scene="tatooine",parent="1177467",local=[1,2,3],world=[10,20,30],
                       yaw=90.0,posture=0,theme_park_jabba=changed,space_access_jabba=False,
                       read_sha=sha256(arm).hexdigest(),observed_ms=x._ms())
            self.write(f"read.{n}.json",json.dumps(row))
        self.respond=lambda: reading(1)
        self.assertEqual(self.ex.self(1)["parent"], "1177467")
        self.assertRaises(ValueError,self.ex.self,1)
        self.respond=lambda: reading(2,True)
        self.assertIs(self.ex.self(2)["theme_park_jabba"], True)
        self.ex.end()
        self.assertEqual((self.folder/"read.end").read_text(),self.ex.setup_sha)
        self.assertRaises(ValueError,self.ex.self,3)

    def test_exclusive_publication_preserves_both_inodes_on_conflict(self):
        import ast
        ast.parse(x._program([]).decode("ascii"), feature_version=(3,6))
        scope = {}
        exec(x._CHILD,scope)
        move, flag = scope["exclusive_rename"]()
        a, b = self.root/"out", self.root/"in"
        a.mkdir()
        b.mkdir()
        handles = []
        for path in (a,b):
            handles.append(os.open(path, os.O_DIRECTORY|os.O_RDONLY))
            self.addCleanup(os.close, handles[-1])
        src, dst = a/"tmp", b/"cast.arm"
        src.write_bytes(b"first")
        ino = src.stat().st_ino
        def publish():
            return move(handles[0],b"tmp",handles[1],b"cast.arm",flag)
        self.assertEqual(publish(),0)
        self.assertFalse(src.exists())
        self.assertEqual((dst.stat().st_ino,dst.stat().st_nlink),(ino,1))
        src.write_bytes(b"second")
        self.assertNotEqual(publish(),0)
        self.assertEqual((src.read_bytes(),dst.read_bytes()),(b"second",b"first"))
        self.assertEqual(dst.stat().st_ino,ino)

    def test_old_linux_requires_verified_header_before_syscall(self):
        import ctypes
        for arch,nr in (("aarch64",276),("x86_64",316)):
            for valid in (True,False):
                scope = dict(os=os,re=x.re,verify=Mock(side_effect=None if valid else ValueError))
                # No Linux files or real syscall. Substitute only the UAPI verification.
                program=x._CHILD.replace("verify_header(path,number)\n", "verify(path,number)\n")
                exec(program,scope)
                sys_call=Mock(return_value=0)
                with patch.object(sys,"platform","linux"), patch.object(os,"uname",
                        return_value=SimpleNamespace(machine=arch)), patch.object(ctypes,"CDLL",
                        return_value=SimpleNamespace(syscall=sys_call)):
                    if valid:
                        move, flag = scope["exclusive_rename"]()
                        scope["_need"]=lambda v:self.assertTrue(v)
                        self.assertEqual(move(10,b"name",11,b"cast.arm",flag),0)
                        self.assertEqual(sys_call.call_args.args[0],nr)
                        self.assertEqual([v.value for v in sys_call.call_args.args[1:]],[10,b"name",11,b"cast.arm",1])
                    else:
                        self.assertRaises(OSError,scope["exclusive_rename"])
                        sys_call.assert_not_called()
                    self.assertEqual(scope["verify"].call_args.args[1],nr)

    def during_publish(self, actions):
        # Simulate the Java writer deterministically at the first incomplete
        # read inside this fixture's temporary child. Never use Docker.
        script = """
_updates = iter(%r)
def finish_piece(_):
    path, change, body = next(_updates)
    if change == "replace":
        with open(path+".replacement","xb") as f:
            os.fchmod(f.fileno(),0o600)
            f.write(body)
        os.replace(path+".replacement", path)
    else:
        with open(path,change) as f:
            f.write(body)
time.sleep = finish_piece
""" % [(str(self.folder/k),change,value) for k,change,value in actions]
        return patch.object(x,"_CHILD",x._CHILD+script)

    def test_just_created_markers_and_json_must_finish_in_place(self):
        self.ex.arm()
        row=self.receipt()
        used=self.folder/"setup.used"
        marker=used.read_bytes()
        used.write_bytes(marker[:10])
        data=(self.folder/"setup.json").read_bytes()
        (self.folder/"setup.json").write_bytes(b"")
        with self.during_publish([("setup.used","ab",marker[10:]),("setup.json","ab",data[:23]),
                                  ("setup.json","ab",data[23:])]):
            self.assertEqual(self.ex.setup(),row)
        self.assertEqual(self.ex.setup_sha,sha256(data).hexdigest())
        self.assertRaises(ValueError,self.ex.setup)

    def test_incomplete_replaced_or_rewritten_receipt_never_authorizes(self):
        for n,change in enumerate(("replace","wb","ab")):
            self.inputs(actor=str(661+n))
            self.ex.arm()
            self.receipt()
            result=self.folder/"setup.json"
            full=result.read_bytes()
            result.write_bytes(b"{" if change=="replace" else b'{"wrong":')
            with self.during_publish([("setup.json",change,full)]):
                self.assertRaises(ValueError,self.ex.setup)
            self.assertIsNone(self.ex.setup_sha)
            self.assertRaises(ValueError,self.ex.cast,self.gate())

    def test_partial_preexisting_hold_prevents_arm(self):
        self.ready()
        hold={k:self.ex._setup[k] for k in x._ENVELOPE}
        hold.update(status="hold",reason="relogin")
        self.write("cast.json","")
        with self.during_publish([("cast.json","ab",json.dumps(hold).encode("ascii"))]):
            self.assertEqual(self.ex.cast(self.gate()),hold)
        self.assertFalse((self.folder/"cast.arm").exists())
        self.assertEqual(self.ex.hold,"cast-hold-relogin")
