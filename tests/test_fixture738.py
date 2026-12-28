import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from swg_test_studio.pull_board import fingerprint
from swg_test_studio.pull_rehearsal import Sandbox, profile
from swg_test_studio.fixture738 import CASE
from swg_test_studio.store import write_json
from test_pull import command


class FixtureTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sim = Sandbox(tmp.name)
        self.private = Path(tmp.name).resolve() / "operator"
        self.private.mkdir(mode=0o700)
        s=self.sim
        s.call("W1","authorize",data=dict(actor="W8",fingerprint=hashlib.sha256(
               (s.keys/"W8").read_bytes()).hexdigest(),capabilities=["preflight","bind738","node","fixture738"],
               slots=["alpha"],surfaces=[],authorization=s.file("approvals/id.md","Original role checked")))
        s.request(CASE,kind="preflight",requires=["bind738"],designated="W8")
        self.j=s.take("W8")
        write_json(self.private/"alpha.json",profile("alpha"))

    def bind(self,actor="W8",slot="alpha",ok=True):
        return command(self.sim,actor,"bind-738","--id",CASE,"--attempt",self.j["attempt"],
                       "--slot",slot,"--directory",self.private,ok=ok)

    def test_single_origin_attestation_keeps_values_private(self):
        self.bind("W1",ok=False)
        self.bind("W7",ok=False)
        self.bind(slot="epsilon",ok=False)
        self.bind(slot="beta",ok=False)
        receipt=self.bind()
        self.assertEqual(dict(slot="alpha",profile=fingerprint(profile("alpha"))),receipt)
        self.assertNotIn("synthetic1",json.dumps(self.sim.call("W1","show",CASE)))
        self.bind(ok=False)

    def advance(self, job, **plan):
        s=self.sim
        done=s.finish(job)
        delivered=s.call("W1","collect",CASE,expected=done["report_sha256"],reason="Synthetic verified")
        ack=s.call("W3","ack",CASE,expected=delivered["receipt"])
        change=s.file("approvals/"+job["attempt"]+".json",dict(id=CASE,prior_attempt=job["attempt"],
             report_sha256=done["report_sha256"],requester="W3",scope="Fresh ordinary owner",authority="Mock"))
        next_job=s.call("W1","advance",CASE,expected=str(ack["version"]),data=change,reason="New phase")
        doc=dict(job["plan"],**plan)
        s.call("W1","ready",CASE,expected=str(next_job["version"]),data=doc)
        if "window" in plan:
            offer = s.assign("W8", CASE)
            s.call("W8", "claim", CASE, attempt=offer["attempt"])
            return s.call("W8", "start", CASE, attempt=offer["attempt"])
        return s.take("W8")

    def change_helper(self, action, *, reject=False):
        s,j=self.sim,self.actor
        token=j["attempt"]
        realm=s.call("W1","status")["realm"]
        before=s.proof(j,"before"+action+str(reject),phase=action,generation=realm["generation"],
                       drained=True,actors_ordinary=True,sessions_closed=True,rollback_verified=True,
                       original_instance=True,local_only=True,baseline_verified=True,no_conflicts=True,
                       dependencies_ready=True)
        if reject:
            with self.assertRaises(ValueError):
                s.call("W8","begin-change",CASE,attempt=token,data=before)
            return
        decision=s.call("W8","begin-change",CASE,attempt=token,data=before)
        self.assertEqual(decision["action"],action)
        stamp="2026-01-02T00:00:00Z"
        gen=fingerprint([realm["instance"],stamp])
        fields=dict(decision["target"],phase=action,action=action,previous=realm["generation"],
                    generation=gen,started_utc=stamp,local_only=True,guards_checked=True)
        if action=="stage":
            fields.update(source=j["plan"]["fixture738"],loaded_helper="2"*64)
            wrong=s.proof(j,"wrongclass",**dict(fields,loaded_helper="f"*64))
            if self.mounted:
                fields["mounted_helper"]=fields.pop("loaded_helper")
                fields["mount_verified"]=True
                for i,change in enumerate((dict(mounted_helper="9"*64),dict(mount_verified=False),
                                           dict(loaded_helper="2"*64))):
                    bad=s.proof(j,"badmount"+str(i),**dict(fields,**change))
                    with self.assertRaises(ValueError):
                        s.call("W8","end-change",CASE,attempt=token,data=bad)
        else:
            fields.update(original_class_restored=True,temporary_files_removed=True,
                          original_configuration_restored=True)
            not_loaded=s.proof(j,"noreload",**fields)
            with self.assertRaises(ValueError):
                s.call("W8","end-change",CASE,attempt=token,data=not_loaded)
            fields["class_reload_verified"]=True
            wrong=s.proof(j,"wrongrollback",**dict(fields,original_class_restored=False))
        with self.assertRaises(ValueError):
            s.call("W8","end-change",CASE,attempt=token,data=wrong)
        after=s.proof(j,"after"+action,**fields)
        receipt=s.call("W8","end-change",CASE,attempt=token,data=after)
        s.call("W1","review-change",CASE,attempt=token,expected=receipt["review_sha256"],reason="Same instance")
        if action=="stage":
            live=s.proof(j,"staged",**dict(decision["target"],generation=gen,started_utc=stamp))
            self.actor=s.call("W8","refresh",CASE,attempt=token,data=live)

    def session(self, node=None, temporary=False, mounted=False):
        self.mounted=mounted
        from unittest.mock import patch
        from swg_test_studio import fixture738
        from swg_test_studio.pull_board import sha
        s=self.sim
        self.bind()
        s.call("W8","finish",CASE,attempt=self.j["attempt"],data=s.report(self.j))
        done=s.call("W1","show",CASE)
        receipt=s.call("W1","collect",CASE,expected=done["report_sha256"],reason="Initial")
        ack=s.call("W3","ack",CASE,expected=receipt["receipt"])
        record=s.file("approvals/compile.json",dict(id=CASE,prior_attempt=self.j["attempt"],
            report_sha256=done["report_sha256"],requester="W3",scope="Prepare private code only",authority="Mock"))
        blocked=s.call("W1","advance",CASE,expected=str(ack["version"]),data=record,reason="Prepare")
        s.call("W1","authorize",data=dict(actor="W8",fingerprint=sha((s.keys/"W8").read_bytes()),
               capabilities=["preflight","prepare738","manual","fixture738","node","world","maintenance"],slots=["alpha"],surfaces=[],
               authorization=s.file("approvals/active.md","Synthetic single owner")))
        s.call("W1","ready",CASE,expected=str(blocked["version"]),data=dict(self.j["plan"],requires=["prepare738"]))
        prep=s.take("W8")
        sample=self.private/"source.java"
        sample.write_text("""
public class base_player {
    public int OnLogin(obj_id self) throws InterruptedException
    {
        boolean ctsDisconnectRequested=false;
        return SCRIPT_CONTINUE;
    }
    public int OnLogout(obj_id self) throws InterruptedException
    {
        return SCRIPT_CONTINUE;
    }
}
""")
        args=dict(directory=str(self.private),base=str(sample),out=str(self.private/"base_player.java"))
        with self.assertRaises(ValueError):
            s.call("W8","prepare-738",CASE,attempt=prep["attempt"],data=args)
        with patch.object(fixture738,"PLAYER_SHA",sha(sample.read_bytes())):
            compiled=s.call("W8","prepare-738",CASE,attempt=prep["attempt"],data=args)
        code=(self.private/"base_player.java").read_text()
        self.assertEqual(1,code.count("createNewItemFunction("))
        self.assertEqual(1,code.count("destroyObject("))
        self.assertIn("children!=null && children.length==0",code)
        self.assertNotIn("synthetic1",code)
        self.assertNotIn("@OWNER@",code)
        options={}
        if temporary:
            target=dict(prep["baseline"],build="3"*64,setup="4"*64)
            options.update(world=True,window=dict(target=target,helper="2"*64,
                approval=s.file("approvals/only.md","Existing grant only"),
                rollback=s.file("procedures/restore.md","Original class")))
        self.actor=self.advance(prep,kind="node" if node else "manual",node=node,requires=["fixture738"],generation=s.call("W1","status")[
             "realm"]["generation"],roles={"fresh":["alpha"]},resources=["bandolier738"],scenes=["tatooine"],
             fixture738=compiled["source"],**options)
        if temporary:
            self.change_helper("stage")
        self.spool=self.private/("studio738-"+compiled["scope"])
        self.spool.mkdir(mode=0o700)
        self.perform("arm",source=compiled["source"],original_owner=True,ordinary=True,scope_verified=True,
                     approved_rollback=True,no_pending_work=True,no_competing_session=True,
                     **(dict(mounted_helper="2"*64,mount_verified=True) if mounted else dict(loaded_build_verified=True)))
        self.prefix=(self.spool/"arm.permit").read_text()
        self.tick=int(self.prefix.split()[3])-840000
        self.session_id="0123456789abcdef"*2
        self.baseline="d"*64

    def perform(self,step,tag=None,**checks):
        s=self.sim
        j=self.actor
        ref=None
        if checks:
            ref=s.file(f'evidence/{j["attempt"]}/{step}.json',dict(id=CASE,attempt=j["attempt"],tester="W8",
                bindings=j["bindings"],generation=j["realm"]["generation"],stage=step,item_tag=tag,**checks))
        return s.call("W8","fixture-738",CASE,attempt=j["attempt"],data=dict(folder=str(self.private),
                       action=step,approval=ref))

    def receipt(self,step,**changes):
        from swg_test_studio.fixture738 import STAGES, RECEIPTS
        from swg_test_studio.pull_board import sha
        i=RECEIPTS.index(step)
        info=dict(session=self.session_id,step=step,actor="1",bag="22",item="33" if i else "0",
                  baseline=self.baseline,free="5",children="baseline" if not i else "absent" if i==5 else "0",
                  observed=str(self.tick+(i+1)*10))
        info.update(changes)
        if i<5:
            used=self.spool/(STAGES[i]+".used")
            used.write_text(sha((self.spool/(STAGES[i]+".permit")).read_bytes()))
            used.chmod(0o600)
        if i==1:
            fresh=self.spool/"new-id.receipt"
            fresh.write_text(self.prefix+" "+self.session_id+" 33")
            fresh.chmod(0o600)
        path=self.spool/(step+".receipt")
        path.write_text(self.prefix+" "+" ".join(info.values()))
        path.chmod(0o600)

    def issue(self):
        self.receipt("ready")
        self.perform("issue",session_matches=True,initialization_complete=True,space_verified=True,
                     active_tables_verified=True,unchanged_inventory=True)

    def test_one_returned_id_custody_child_guards_and_later_removal(self):
        self.session()
        self.issue()
        with self.assertRaises(ValueError):
            self.perform("issue")
        for invalid in (dict(children="1"),dict(children="null"),dict(item="0"),dict(item="34"),
                        dict(actor="3"),dict(bag="24"),dict(baseline="f"*64),dict(session="a"*32)):
            self.receipt("issued",**invalid)
            with self.assertRaises(ValueError):
                self.perform("inspect")
        self.receipt("issued")
        tag=self.perform("inspect")["item_tag"]
        self.receipt("before")
        before=self.perform("view")["before"]
        self.perform("checked",tag,same_item=True,inspection_concluded=True,no_transfer=True,no_mutation=True,
                     before=before,observation="pass")
        self.receipt("after")
        self.perform("remove",tag,exact_new_item=True,empty_rechecked=True,no_other_inventory_change=True,
                     safe_removal=True)
        self.receipt("pending")
        with self.assertRaises(FileNotFoundError):
            self.perform("verify")
        self.receipt("absent",observed=str(self.tick+50))
        with self.assertRaises(ValueError):
            self.perform("verify")
        self.receipt("absent")
        result=self.perform("verify",tag,same_authority=True,later_turn=True,absence_verified=True,
                            no_pending_operation=True,remaining_state_unchanged=True)
        self.assertEqual("complete",result["stage"])
        j=self.actor
        report=self.sim.report(j)
        report["evidence"]=self.sim.file(f'evidence/{j["attempt"]}/settlement.json',dict(id=CASE,
            tester="W8",attempt=j["attempt"],bindings=j["bindings"],stage="settled",item_tag=tag,
            generation=j["realm"]["generation"],
            remaining_state_unchanged=True,chain=result["chain"]))
        done=self.sim.call("W8","finish",CASE,attempt=j["attempt"],data=report)
        self.assertEqual("submitted",done["status"])
        self.assertNotIn(self.session_id,json.dumps(done))

    def test_incomplete_or_changed_session_holds_pending_approval(self):
        self.session()
        self.issue()
        self.receipt("issued")
        self.perform("inspect")
        self.receipt("before",children="null")
        with self.assertRaises(ValueError):
            self.perform("view")
        with self.assertRaisesRegex(ValueError,"Hold"):
            self.sim.finish(self.actor)
        self.assertFalse((self.spool/"remove.permit").exists())
