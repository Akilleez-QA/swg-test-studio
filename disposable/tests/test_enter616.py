"""All I/O, termios, signal masks and monotonic time are simulated."""
from copy import deepcopy
from types import SimpleNamespace
import signal
import stat
import termios
import unittest
from unittest.mock import Mock, patch

import enter616 as control


class Enter616(unittest.TestCase):
    def setUp(self):
        stdin = SimpleNamespace(fileno=lambda: 0)
        stderr = SimpleNamespace(fileno=lambda: 2)
        self.sys = SimpleNamespace(stdin=stdin, __stdin__=stdin, stderr=stderr, __stderr__=stderr)
        self.tty = dict(st_mode=stat.S_IFCHR, st_dev=4, st_ino=5, st_rdev=7)
        self.os = Mock()
        self.os.getenv.return_value = None
        self.os.isatty.return_value = True
        self.os.tcgetpgrp.return_value = self.os.getpgrp.return_value = 4
        self.os.fstat.return_value = SimpleNamespace(**self.tty)
        self.os.read.return_value = b"\r"
        self.os.write.return_value = len(control._PROMPT)
        self.sig = Mock(wraps=signal)
        self.sig.SIG_BLOCK, self.sig.SIG_SETMASK = signal.SIG_BLOCK, signal.SIG_SETMASK
        self.sig.pthread_sigmask = Mock(return_value={signal.SIGUSR1})
        self.sig.sigpending = Mock(return_value=set())
        self.now = 0.0
        self.after = 0.4
        self.pending = False
        self.before = [0xffff, 0, 0, 0xffff, 0, 0, [b"x"] * termios.NCCS]
        self.term = SimpleNamespace(**{k:getattr(termios,k) for k in dir(termios) if k.isupper()},
                                    tcgetattr=Mock(return_value=deepcopy(self.before)), tcsetattr=Mock())
        self.guard = Mock(return_value=None)
        self.enterContext(patch.multiple(control, sys=self.sys, os=self.os, signal=self.sig,
                          time=SimpleNamespace(monotonic=lambda: self.now), termios=self.term,
                          select=SimpleNamespace(select=self.poll)))

    def poll(self, read, write, errors, timeout):
        self.assertEqual((read,write,errors), ([0],[],[0]))
        self.now += timeout
        ready = self.pending or (self.now >= self.after and not self.os.read.called)
        return ([0] if ready else [], [], [])

    def restored(self):
        self.assertEqual(self.term.tcsetattr.call_args.args, (0,termios.TCSANOW,self.before))
        self.sig.pthread_sigmask.assert_called_with(signal.SIG_SETMASK, {signal.SIGUSR1})

    def test_both_declarations_need_one_fresh_return(self):
        for source in ("tester", "manual"):
            self.now = 0
            self.os.reset_mock()
            self.guard.reset_mock()
            self.assertIsNone(control.enter(source, self.guard))
            self.os.read.assert_called_once_with(0,1)
            self.os.write.assert_called_once_with(2,control._PROMPT)
            self.assertGreaterEqual(self.guard.call_count,3)
            mode = self.term.tcsetattr.call_args_list[-2].args[2]
            self.assertFalse(mode[0] & (termios.ICRNL|termios.INLCR|termios.IGNCR))
            self.assertFalse(mode[3] & (termios.ICANON|termios.ECHO|termios.ECHONL))
            self.assertTrue(mode[3] & termios.ISIG)
            self.restored()

    def test_declared_source_local_foreground_same_tty(self):
        self.assertRaises(ValueError,control.enter,"active",self.guard)
        self.os.getenv.return_value = "remote"
        self.assertRaises(ValueError,control.enter,"manual",self.guard)
        self.os.getenv.return_value = None
        self.os.isatty.return_value = False
        self.assertRaises(ValueError,control.enter,"tester",self.guard)
        self.os.isatty.return_value = True
        self.os.tcgetpgrp.return_value = 88
        self.assertRaises(ValueError,control.enter,"tester",self.guard)
        self.os.tcgetpgrp.return_value = 4
        self.os.fstat.side_effect = lambda fd: SimpleNamespace(**dict(self.tty,st_rdev=7+fd))
        self.assertRaises(ValueError,control.enter,"tester",self.guard)
        self.guard.assert_not_called()
        self.os.read.assert_not_called()
        self.term.tcsetattr.assert_not_called()

    def test_prequeued_and_buffered_partial_input(self):
        self.pending = True
        self.assertRaises(ValueError,control.enter,"manual",self.guard)
        self.term.tcsetattr.assert_not_called()
        self.pending = False
        self.term.tcsetattr.side_effect = lambda *args: setattr(self,"pending",True)
        self.assertRaises(ValueError,control.enter,"manual",self.guard)
        self.os.write.assert_not_called()
        self.os.read.assert_not_called()
        self.restored()

    def test_timeout_and_guard_loss(self):
        self.after = 40
        self.assertRaises(ValueError,control.enter,"tester",self.guard)
        self.assertAlmostEqual(self.now,20)
        self.os.read.assert_not_called()
        self.restored()
        self.guard.side_effect = [None,False]
        self.assertRaises(ValueError,control.enter,"tester",self.guard)
        self.restored()
        self.after = self.now + 0.1
        self.guard.side_effect = [None,RuntimeError("private detail")]
        with self.assertRaises(ValueError) as problem:
            control.enter("tester",self.guard)
        self.assertNotIn("private detail",str(problem.exception))
        self.os.read.assert_called_once_with(0,1)
        self.restored()

    def test_no_line_eof_or_multiple_keys(self):
        for key in (b"\n",b"x",b"",b"\r"):
            self.now = 0
            self.os.reset_mock()
            def read(fd,n):
                self.pending = key == b"\r"
                return key
            self.os.read.side_effect = read
            self.assertRaises(ValueError,control.enter,"manual",self.guard)
            self.os.read.assert_called_once_with(0,1)
            self.restored()

    def test_foreground_loss_signal_and_interrupt_restore(self):
        def lost(*args):
            self.os.tcgetpgrp.return_value = 9
            return len(control._PROMPT)
        self.os.write.side_effect = lost
        self.assertRaises(ValueError,control.enter,"tester",self.guard)
        self.restored()
        self.os.tcgetpgrp.return_value = 4
        self.os.write.side_effect = None
        self.sig.sigpending.side_effect = [set(),set(),{signal.SIGTERM}]
        self.assertRaises(ValueError,control.enter,"tester",self.guard)
        self.restored()
        self.sig.sigpending.side_effect = None
        self.os.write.side_effect = KeyboardInterrupt()
        self.assertRaises(KeyboardInterrupt,control.enter,"tester",self.guard)
        self.os.read.assert_not_called()
        self.restored()
