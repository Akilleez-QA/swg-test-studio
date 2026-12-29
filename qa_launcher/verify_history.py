"""Both named C1198 phases from synthetic M26 original and archived duties."""
from copy import deepcopy
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch
import bridge1198,continue1198,fresh_operator,intake1176
import release1198 as release
import service1198
import fresh_queue as q
import fresh_create
import test_queue1176 as base
import test_transition1198 as sim
from swg_test_studio import driver_claim,pull_board
from swg_test_studio.pull_board import fingerprint as pin
ENT,SHOP=intake1176.CASES


class Operators(unittest.TestCase):
    def test_both(self):
        h=sim.Transition1198()
        self.addCleanup(h.doCleanups)
        h.setUp()
        self.enterContext(patch.object(release,"PARENT",h.generation))
        import phase1210 as p
        import foreground1210 as fg
        from pathlib import Path
        import importlib.util as iu
        def legacy(name):
            path=Path(__file__).resolve().parent.parent/"common1198-studio"/(name+".py")
            spec=iu.spec_from_file_location("prior_"+name,path)
            mod=iu.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
        oldq=legacy("fresh_queue")
        oldq._code=legacy("intake1176").release_code
        self.assertEqual(oldq._code("entertainer367"),p.OLD_CODE)
        h.inspect()
        h.submit()
        h.collect()
        with patch.object(continue1198,"queue",oldq):
            for k,field in ((SHOP,"expected"),(ENT,"attempt")):
                continue1198.corrected(h.w1,k,h.before["fresh766"][k][field])
        m27=h.f.state()
        rows=m27["fresh766"]
        expected={k:rows[k]["attempt"] for k in (ENT,SHOP)}
        self.enterContext(patch.multiple(p.a,GEN=h.gen,REPORT=h.digest,
            OFFERS={k:(v["tester"],v["version"],v["attempt"][:10],v["deadline"]) for k,v in rows.items() if k in expected}))
        def issue(case):
            return p.corrected(h.w1,case,expected[case])
        self.assertRaises(ValueError,issue,ENT)
        now=max(rows[k]["deadline"] for k in expected)+1
        self.enterContext(patch.object(time,"time",return_value=now))
        with h.f.board() as (_,state):
            state["fresh766"][SHOP]=p.a.archive(rows[SHOP],now)
        self.assertRaises(ValueError,issue,ENT)
        with h.f.board() as (_,state):
            state["fresh766"][ENT]=p.a.archive(rows[ENT],now)
        self.assertRaises(ValueError,issue,ENT)
        with h.f.board() as (_,state):
            state["realm"]["observed"]=now
        from qa_launcher.recovery import recover,store,FIELD
        from types import SimpleNamespace as Tmp
        from tempfile import TemporaryDirectory
        home=self.enterContext(TemporaryDirectory())
        self.enterContext(patch("qa_launcher.recovery.pwd.getpwuid",return_value=Tmp(pw_dir=home)))
        with patch("qa_launcher.recovery.authorize"):
            recover(h.root)
        import beta264,sqlite3,json
        from contextlib import closing
        with closing(sqlite3.connect((h.root/pull_board.DIRECTORY/"queue.sqlite3").as_uri()+"?mode=ro",uri=True)) as con:
            rev=json.loads(con.execute("SELECT body FROM board WHERE id=1").fetchone()[0])[FIELD][-1]["revision"]
        h.w1=(h.root,"W1",store(h.root,"W1",rev))
        for who in ("W3","W8"):
            h.temp.ctx[who]=(h.root,who,store(h.root,who,rev))
        read=lambda:beta264.snapshot(*h.w1)
        before=read()
        self.assertRaises(ValueError,p.corrected,h.w2,SHOP,expected[SHOP])
        self.assertRaises(ValueError,p.corrected,h.w1,ENT,expected[SHOP])
        bad=deepcopy(before)
        bad["fresh766"][ENT]["expired1209"]["prior"]["action"]=True
        self.assertRaises(ValueError,p.project,h.root,bad)
        print("archives checked",flush=True)
        offers=[]
        for k in (ENT,SHOP):
            who=rows[k]["tester"]
            def dispatch(_):
                offers.append(issue(k))
                return offers[-1]["attempt"][:10]
            with patch.object(fg.sys.stdin,"isatty",return_value=True),patch.object(fg.sys.stdout,"isatty",return_value=True),patch("builtins.input",side_effect=dispatch),patch.object(fg.fresh_operator,"run") as op:
                fg.run(h.temp.ctx[who],k,"work","lib")
                op.assert_called_once_with(h.temp.ctx[who],k,offers[-1]["attempt"],"work","lib")
        print("both offers",flush=True)
        self.assertEqual(offers,[issue(ENT),issue(SHOP)])
        self.assertNotEqual(offers[0]["bindings"],offers[1]["bindings"])
        self.assertEqual([(r["tester"],r["version"]) for r in offers],[("W3",14),("W8",17)])

        jobs=[]
        for o in offers:
            case,who,a=o["id"],o["tester"],o["attempt"]
            self.assertEqual(o["generation"],h.gen)
            self.assertNotEqual(a,h.before["fresh766"][case]["attempt"])
            self.assertRaises(ValueError,q.begin,h.temp.ctx["W7"],case,a)
            args=h.temp.ctx[who],case,a
            row=q.begin(*args)
            self.assertEqual(row["history"][2]["prior"],before["fresh766"][case])
            self.assertEqual(row["history"][1]["prior"],h.before["fresh766"][case])
            self.assertEqual(row["history"][0]["prior"]["version"],6)
            self.assertEqual(row["request_sha"],h.temp.issued["fresh766"][case]["request_sha"])
            self.assertEqual(row["serial"],4)
            fresh_create._ticket(q.ticket(args[0],row))
            profile=dict(characterId="679810"+who[1],username="qa"+who[1]*13,scene="tatooine")
            slot=o["bindings"]["actor"]
            b=dict(slot=slot,attempt=a,status="created",roster_confirmed=True,profile=pin(profile),
                   actor="actor_"+pin(["object",profile["characterId"]]),
                   account="account_"+pin(["user",profile["username"]]),created_ms=int(time.time()*1000))
            q.birth(*args,b,profile)
            owner=dict(pool=[slot],operation=pin(a)[:32],server_sha256=row["baseline"]["build"])
            q.supervisor(*args,owner)
            t=fresh_operator._task(q.check(*args))
            jobs.append(SimpleNamespace(args=args,task=t,owner=owner,records={},setup=pin(["setup",t])))
        full=read()
        self.assertEqual(len(full["fresh_actors"]),len(before["fresh_actors"])+2)
        self.assertEqual(p.project(h.root,full)[0]["fresh766"],before["fresh766"])
        self.assertEqual(p.project(h.root,full)[0]["fresh_actors"],before["fresh_actors"])
        helper=base.Queue1176()
        for job in jobs:
            who=job.task["tester"]
            case=job.task["id"]
            self.assertRaises(ValueError,issue,case)
            if case==SHOP:
                self.assertRaises(ValueError,q.record,*job.args,"use",helper.proof(job,"use"))
            for step in intake1176.STEPS[case]:
                helper.act(job,step)
            result=helper.result(job)
            report=q.observed(*job.args,result)
            end=dict(world_entered=True,process_ended=True,ordinary_logout=True,frame="loggedOut")
            with patch.object(driver_claim,"leave"):
                q.retired(*job.args,end,job.owner)
            q.collect(h.w1,case,report["expected"],"pass","Synthetic host sequence only")
            self.assertRaises(ValueError,issue,case)
        final=read()
        for key in ("jobs","members","holds","continuity1180","continuity1155"):
            self.assertEqual(final[key],before[key])
        self.assertEqual(bridge1198.checkpoint(h.root,service1198.rewind(h.root,p.project(h.root,final)[1])),h.temp.checkpoint)
