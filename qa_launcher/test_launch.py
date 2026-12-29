"""Run inside the matching signed C766 software distribution. Synthetic board only."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import pty
import select
import sqlite3
import sys
import tempfile
import unittest

HOST = Path(__file__).resolve().parent.parent


@unittest.skipUnless((HOST / "phase1210.py").is_file(), "requires the signed C1210 distribution")
class Terminal(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / "board"
        self.db = self.root / ".studio-pull" / "queue.sqlite3"
        self.db.parent.mkdir(parents=True)
        self.keys = {}
        hashes = {}
        for who in ("W1", "W3", "W8"):
            path = self.keys[who] = self.base / ("private-" + who)
            path.write_bytes(os.urandom(32))
            path.chmod(0o600)
            hashes[who] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.cases = {"W3": "Controller-P13-367", "W8": "Controller-P13-219"}
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("CREATE TABLE board(id integer,body text)")
            state = dict(format=1, root=str(self.root), inode=self.db.stat().st_ino,
                         manager=hashes.pop("W1"), members={k:dict(fingerprint=v) for k,v in hashes.items()},
                         fresh766={c:dict(tester=w, version=1, status="expired", stage="expired-unentered")
                                   for w,c in self.cases.items()})
            db.execute("INSERT INTO board VALUES(1,?)", (json.dumps(state),))
        self.prior = self.db.read_bytes()

    def start(self, role, selected):
        pid, fd = pty.fork()
        if not pid:
            os.execve(sys.executable, [sys.executable, "-IB", str(HOST / "qa_launcher" / "launch.py"),
                     role, "--board", str(self.root)], {"PATH":"/usr/bin:/bin","TERM":"xterm"})
        def until(prompt):
            data = b""
            while prompt not in data:
                self.assertTrue(select.select([fd], [], [], 8)[0])
                part = os.read(fd, 4096)
                self.assertTrue(part, repr(data))
                data += part
            self.assertNotIn(str(self.base).encode(), data)
            return data
        until(b"blank cancels")
        os.write(fd, (str(self.keys[selected])+"\n").encode())
        return pid, fd, until

    def test_manager(self):
        pid, fd, until = self.start("W1", "W1")
        self.assertIn(b"Controller-P13-367",until(b"Return to exit"))
        os.write(fd, b"status\n")
        self.assertIn(b"Controller-P13-219",until(b"Return to exit"))
        os.write(fd,b"\n")
        self.assertEqual(os.waitpid(pid,0)[1],0)
        os.close(fd)
        self.assertEqual(self.prior,self.db.read_bytes())

    def test_independent_authentication(self):
        rows=[self.start(w,w) for w in self.cases]
        for pid,fd,until in rows:
            self.assertIn(b"authenticated",until(b"archive or unentered offer"))
            self.assertNotEqual(os.waitpid(pid,0)[1],0)
            os.close(fd)
        self.assertEqual(self.prior,self.db.read_bytes())

    def test_wrong_selection(self):
        for who,key in [('W1','W3'),('W3','W8'),('W8','W1')]:
            pid,fd,until=self.start(who,key)
            self.assertNotIn(b"authenticated",until(b"Stopped at board authentication"))
            self.assertNotEqual(os.waitpid(pid,0)[1],0)
            os.close(fd)
