from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from qa_launcher import recovery as r
from swg_test_studio import pull_board as b


class Recovery(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        home = Path(t.name).resolve()
        self.enterContext(patch.object(r.pwd,"getpwuid",return_value=SimpleNamespace(pw_dir=str(home))))
        self.home=home
        self.routes={w:"synthetic-"+w for w in r.ROLES}
        (home/"routes.json").write_text(json.dumps(self.routes))
        self.enterContext(patch.object(r,"HERE",home))
        self.root = home / "synthetic"
        d = self.root / b.DIRECTORY
        d.mkdir(parents=True,mode=0o700)
        refs = self.root / "approvals"
        refs.mkdir()
        (refs/"fixture").write_text("approved")
        self.db=d/"queue.sqlite3"
        self.keys={}
        for who in (*r.ROLES,"W7"):
            self.keys[who]=home/who
            b.make_key(self.keys[who])
        self.roles={who:b.key_hash(self.root,key) for who,key in self.keys.items()}
        with closing(sqlite3.connect(self.db)) as c, c:
            c.execute("CREATE TABLE board(id INTEGER PRIMARY KEY,body TEXT)")
            c.execute("CREATE TABLE audit(seq INTEGER PRIMARY KEY,stamp INTEGER,actor TEXT,action TEXT,job TEXT,data TEXT)")
            s=dict(root=str(self.root),inode=self.db.stat().st_ino,format=1,manager=self.roles["W1"],now=1,
                   jobs={"legacy":dict(status="quarantined",tester="W8",tester_detached={"manager":"W1"})},
                   holds={"held":dict(locks=["surface:reserved"])},fresh766={},members={})
            for who in ("W2","W3","W7","W8"):
                s["members"][who]=dict(fingerprint=self.roles[who],capabilities=["protocol"],
                    authorization={"path":"approvals/fixture","sha256":b.sha(b"approved")})
            c.execute("INSERT INTO board VALUES(1,?)",(json.dumps(s),))
        self.before=self.state()

    def state(self):
        with closing(sqlite3.connect(self.db)) as c, c:
            return json.loads(c.execute("SELECT body FROM board").fetchone()[0])

    def test_full_rotation_and_restart(self):
        with patch.object(r,"authorize") as os_sheet:
            tag=r.recover(self.root,preview=True)
            os_sheet.assert_not_called()
            self.assertRaises(ValueError,r.recover,self.root,expected="different")
            os_sheet.assert_not_called()
            r.recover(self.root,expected=tag)
            os_sheet.assert_called_once()
        s=self.state()
        view=r.old_view(s)
        self.assertEqual(self.before,view)
        for who in r.ROLES:
            with self.assertRaises(ValueError):
                with b.transaction(self.root,who,self.keys[who]):pass
            key=r.store(self.root,who,s[r.FIELD][-1]['revision'])
            with b.transaction(self.root,who,key):pass
        self.assertEqual(s["members"]["W7"],self.before["members"]["W7"])
        with b.transaction(self.root,"W7",self.keys["W7"]):pass
        s["members"]["W3"]["capabilities"].append("gui")
        self.assertRaises(ValueError,r.old_view,s)

    def test_denied_and_active(self):
        with patch.object(r,"authorize",side_effect=PermissionError):
            self.assertRaises(PermissionError,r.recover,self.root)
        self.assertEqual(self.state(),self.before)
        s=self.state()
        s["fresh766"]["case"]=dict(tester="W3",status="running")
        with closing(sqlite3.connect(self.db)) as c, c:c.execute("UPDATE board SET body=?",(json.dumps(s),))
        with patch.object(r,"authorize") as os_sheet:
            self.assertRaises(ValueError,r.recover,self.root)
            os_sheet.assert_not_called()
        self.assertEqual(self.state(),s)

    def test_wrong_os_owner(self):
        with patch.object(r.os,"geteuid",return_value=0):
            self.assertRaises(ValueError,r.recover,self.root)
        self.assertEqual(self.state(),self.before)

    def test_race_and_disk_failure(self):
        def race(tag,roles):
            with closing(sqlite3.connect(self.db)) as c, c:
                c.execute("UPDATE board SET body=replace(body,'reserved','changed')")
        with patch.object(r,"authorize",side_effect=race):
            self.assertRaises(ValueError,r.recover,self.root)
        with patch.object(r,"authorize"),patch.object(b,"make_key",side_effect=OSError):
            self.assertRaises(OSError,r.recover,self.root)
        self.assertEqual(r.identities(self.state()),r.identities(self.before))

    def test_terminal_reentry(self):
        with patch.object(r,"authorize"):
            r.recover(self.root)
        code="""
from pathlib import Path
from types import SimpleNamespace
import pwd,sys
sys.path.insert(0,sys.argv[1])
import managed,recovery
recovery.HERE=managed.HERE=Path(sys.argv[2])
pwd.getpwuid=lambda uid,home=sys.argv[2]:SimpleNamespace(pw_dir=home)
sys.argv=['managed.py',sys.argv[3],'check']
raise SystemExit(managed.main())
"""
        for who in (*r.ROLES,'W7'):
            out=subprocess.run([sys.executable,'-IB','-c',code,str(Path(__file__).resolve().parent),
                                str(self.home),str(self.root)],capture_output=True,text=True,
                               env={'PATH':'/usr/bin:/bin','CODEX_THREAD_ID':'synthetic-'+who})
            self.assertEqual(out.returncode==0,who!='W7',out.stderr)
            self.assertNotIn(str(self.home),out.stdout+out.stderr)
            if who!='W7':
                self.assertIn(who+' current selection verified',out.stdout)

    def test_independent_owner_and_unaffected_roles(self):
        with patch.object(r,"authorize"):
            r.recover(self.root,roles=("W1","W3","W8"))
            state=self.state()
            self.assertEqual(state["members"],self.before["members"])
            self.assertEqual(state["manager"],self.before["manager"])
            self.assertEqual(state["jobs"],self.before["jobs"])
            self.assertEqual(state["holds"],self.before["holds"])
            with b.transaction(self.root,"W2",self.keys["W2"]):pass
            w3=r.store(self.root,"W3",state[r.FIELD][0]["revision"])
            with b.transaction(self.root,"W3",w3):pass
            r.recover(self.root,roles=("W1","W2"))
            with b.transaction(self.root,"W3",w3):pass
            with self.assertRaises(ValueError):
                with b.transaction(self.root,"W2",self.keys["W2"]):pass
            self.assertEqual(self.state()["members"],state["members"])
            with self.assertRaises(ValueError):
                r.recover(self.root,roles=("W3",))

    def test_real_parked_trigger(self):
        state=self.before
        state["jobs"]["W3-185-redeed"]=dict(status="parked",tester=None,pause365={"protected":True})
        state["setup"]={"slots":{"gamma":{"actor":"original"}}}
        with closing(sqlite3.connect(self.db)) as c,c:
            c.execute("UPDATE board SET body=?",(json.dumps(state),))
            c.execute((Path(__file__).parent/"park365.sql").read_text())
        with patch.object(r,"authorize"):
            r.recover(self.root)
        with closing(sqlite3.connect(self.db)) as c,c:
            self.assertEqual(c.execute("SELECT count(*) FROM audit WHERE action='mac-owner-recovery'").fetchone()[0],1)
            self.assertEqual(self.state()["members"],state["members"])
            for field in ("$.members.W2","$.setup.slots.gamma","$.jobs.W3-185-redeed"):
                with self.assertRaisesRegex(sqlite3.IntegrityError,"Retain disconnected"):
                    c.execute("UPDATE board SET body=json_remove(body,?)",(field,))
        self.assertEqual(r.old_view(self.state()),state)
        w2=r.store(self.root,"W2",self.state()[r.FIELD][-1]["revision"])
        with patch.object(b.time,"time",return_value=state["now"]):
            with b.transaction(self.root,"W2",w2) as (_, recovered):
                self.assertEqual(recovered["jobs"],state["jobs"])
                self.assertEqual(recovered["setup"],state["setup"])
                self.assertEqual(recovered["members"],state["members"])
        self.assertEqual(r.old_view(self.state()),state)
