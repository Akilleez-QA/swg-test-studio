"""Terminal processing using only the isolated C616 mocks."""
import time
import unittest
import test_enter616
from fresh_input import MODES, select


class FreshInput(unittest.TestCase):
    def setUp(self):
        self.tty = f = test_enter616.Enter616()
        self.addCleanup(f.doCleanups)
        f.setUp()
        f.os.write.side_effect = lambda fd, value: len(value)
        self.task = dict(id="Controller-P03-727",tester="W3",mode="medic725",slot="qa01",
                         plan_kind="protocol",kind="ordinary",scene="tatooine",scope766="C766AUTO",
                         attempt="1"*32,scope="2"*64,actor_binding="3"*64,digest="4"*64,
                         generation="5"*64,expires=int(time.time())+300)

    def test_foreground_control_each_case_matches_actual_binding(self):
        for i, (case, mode) in enumerate(MODES.items()):
            f = self.tty
            f.now = 0
            f.os.reset_mock()
            task = dict(self.task,id=case,mode=mode,slot=f"qa0{i+1}",tester=("W2","W3","W7","W8")[i])
            result = select(task,f.guard)
            f.os.read.assert_called_once_with(0,1)
            f.restored()
            self.assertIn(case.encode(), f.os.write.call_args.args[1])
            self.assertNotIn(b"beta", f.os.write.call_args.args[1])
            self.assertEqual(result["control"],"enter-world")
            self.assertEqual(result["actor_binding"], task["actor_binding"])
            self.assertEqual(result["slot"],task["slot"])
            self.assertEqual(result["scope"],task["scope"])
            self.assertEqual(result["event"],"keypress")
            self.assertTrue(result["processed"]>0)

    def test_no_legacy_roles_queued_input_or_pipe(self):
        f = self.tty
        for change in (dict(scope766="other"),dict(slot="beta"),dict(tester="W1"),dict(mode="jedi442"),
                       dict(kind="admin"),dict(actor_binding="0"*64)):
            self.assertRaises(ValueError,select,dict(self.task,**change),f.guard)
        f.pending = True
        self.assertRaises(ValueError,select,self.task,f.guard)
        f.pending = False
        f.os.isatty.return_value = False
        self.assertRaises(ValueError,select,self.task,f.guard)
        f.os.read.assert_not_called()

    def test_withdrawal_while_waiting(self):
        f = self.tty
        f.guard.side_effect = [True,False]
        self.assertRaises(ValueError,select,self.task,f.guard)
        f.os.read.assert_not_called()
        f.restored()
