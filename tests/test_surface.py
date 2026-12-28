"""Synthetic Win32 calls only, including on a native Windows test runner."""
import ctypes as c
from dataclasses import replace
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from swg_test_studio import surface as sw


S = sw.Surface(0x24680, 420, 2**40 + 17, r"C:\Fixture\SwgClient_r.exe", 3, 2, "FixtureDesk")
APPROVED = dict(surface_approved=True, overlay_approved=True)
BGRX = bytes([3, 2, 1, 92, 6, 5, 4, 0, 9, 8, 7, 1,
              12, 11, 10, 66, 15, 14, 13, 255, 18, 17, 16, 2])


class Fake:
    """Only API calls explicitly allowed by the isolated surface contract."""
    def __init__(self):
        self.hwnd, self.pid, self.tid = S.hwnd, S.pid, 432
        self.desktop = S.desktop
        self.active = 0
        self.created = S.created_100ns
        self.path = S.executable
        self.width, self.height = S.width, S.height
        self.pixels = c.create_string_buffer(len(BGRX))
        self.GetCurrentThreadId = Mock(return_value=200)
        self.GetCurrentProcessId = Mock(return_value=201)
        self.GetThreadDesktop = Mock(side_effect=lambda tid: tid + 100)
        self.OpenProcess = Mock(return_value=10)
        self.CloseHandle = Mock(return_value=1)
        self.WaitForSingleObject = Mock(return_value=0x102)
        self.GetAncestor = Mock(return_value=S.hwnd)
        self.IsWindowVisible = Mock(return_value=1)
        self.IsWindowEnabled = Mock(return_value=1)
        self.IsIconic = Mock(return_value=0)
        self.GetThreadDpiAwarenessContext = Mock(return_value=99)
        self.GetWindowDpiAwarenessContext = Mock(return_value=99)
        self.AreDpiAwarenessContextsEqual = Mock(side_effect=lambda a, b: a == b)
        self.CreateCompatibleDC = Mock(return_value=21)
        self.SelectObject = Mock(side_effect=lambda dc, obj: {31: 32, 32: 31}[obj])
        self.GdiFlush = Mock(return_value=1)
        self.PrintWindow = Mock(side_effect=self.paint)
        self.DeleteDC = Mock(return_value=1)
        self.DeleteObject = Mock(return_value=1)
        self.SendMessageTimeoutW = Mock(return_value=1)

    def GetWindowThreadProcessId(self, hwnd, pid):
        if hwnd != self.hwnd:
            return 0
        pid._obj.value = self.pid
        return self.tid

    def GetUserObjectInformationW(self, desk, index, buf, size, used):
        if index == 2:
            buf.value = self.desktop
        elif index == 6:
            buf._obj.value = self.active
        else:
            raise AssertionError("unapproved desktop query")
        return 1

    def GetProcessTimes(self, handle, created, *_):
        created._obj.value = self.created
        return 1

    def QueryFullProcessImageNameW(self, handle, flags, buf, length):
        buf.value = self.path
        length._obj.value = len(self.path)
        return 1

    def GetClientRect(self, hwnd, rect):
        rect._obj.right, rect._obj.bottom = self.width, self.height
        return 1

    def CreateDIBSection(self, dc, header, mode, address, section, offset):
        h = header._obj
        self.layout = (dc, h.size, h.width, h.height, h.bits, h.planes, h.compression,
                       h.image, mode, section, offset)
        if h.image != c.sizeof(self.pixels):
            raise AssertionError("unexpected mock allocation size")
        address._obj.value = c.addressof(self.pixels)
        return 31

    def paint(self, hwnd, dc, flags):
        self.pixels.raw = BGRX
        return 1


class SurfaceTests(unittest.TestCase):
    def setUp(self):
        self.api = Fake()
        mock = patch.object(sw, "_native", return_value=self.api)
        self.loader = mock.start()
        self.addCleanup(mock.stop)

    def test_identity_exact_including_creation_high_bits(self):
        self.assertEqual(sw.identity(S.hwnd, desktop=S.desktop), S)
        self.assertIs(sw.validate(S), True)
        self.assertEqual(self.api.OpenProcess.call_args.args, (0x101000, False, S.pid))
        self.assertEqual(self.api.CloseHandle.call_count, 2)
        self.assertNotIn(S.executable, repr(S))

    def test_wrong_expected_values_block_both_actions(self):
        for changes in (dict(pid=421), dict(hwnd=S.hwnd+1), dict(width=4),
                        dict(height=3), dict(created_100ns=17), dict(desktop="OtherDesk"),
                        dict(executable=r"D:\Other\SwgClient_r.exe")):
            expected = replace(S, **changes)
            self.assertIs(sw.validate(expected), False)
            with self.assertRaises(sw.SurfaceError):
                sw.capture(expected)
            with self.assertRaises(sw.SurfaceError):
                sw.key(expected, **APPROVED)
        self.api.CreateCompatibleDC.assert_not_called()
        self.api.SendMessageTimeoutW.assert_not_called()

    def test_bad_bindings_rejected_before_native_loading(self):
        for changes in (dict(hwnd=0), dict(hwnd=-1), dict(hwnd=0xffff), dict(hwnd=True),
                        dict(hwnd=2**64), dict(hwnd=0x10000ffff), dict(pid=0),
                        dict(width=8193), dict(width=True), dict(width=8192, height=8192),
                        dict(created_100ns=0), dict(created_100ns=2**64),
                        dict(executable="SwgClient_r.exe"), dict(executable=r"C:\bad.exe"),
                        dict(executable=r"C:\Temp\..\SwgClient_r.exe"),
                        dict(desktop="Default"), dict(desktop="winlogon"), dict(desktop="")):
            expected = replace(S, **changes)
            self.assertIs(sw.validate(expected), False)
            with self.assertRaises(sw.SurfaceError):
                sw.key(expected, **APPROVED)
        self.assertIs(sw.validate(None), False)
        self.loader.assert_not_called()

    def test_foreign_or_input_desktop_and_process_rejected(self):
        for field, value in (("active", 1), ("desktop", "Default"), ("pid", 201)):
            with patch.object(self.api, field, value), self.assertRaises(sw.SurfaceError):
                sw.key(S, **APPROVED)
        self.api.GetThreadDesktop.side_effect = [501, 0]
        with self.assertRaises(sw.SurfaceError):
            sw.capture(S)
        self.api.PrintWindow.assert_not_called()
        self.api.SendMessageTimeoutW.assert_not_called()

    def test_process_exit_unreadable_or_unsupported_windows(self):
        for method, value in (("WaitForSingleObject", 0), ("WaitForSingleObject", -1),
                              ("OpenProcess", 0), ("GetProcessTimes", 0),
                              ("GetClientRect", 0), ("GetUserObjectInformationW", 0),
                              ("QueryFullProcessImageNameW", 0), ("GetAncestor", 91),
                              ("IsWindowVisible", 0), ("IsWindowEnabled", 0), ("IsIconic", 1),
                              ("GetWindowDpiAwarenessContext", 98)):
            with patch.object(self.api, method, return_value=value):
                self.assertIs(sw.validate(S), False)
                with self.assertRaises(sw.SurfaceError):
                    sw.key(S, **APPROVED)
        self.api.SendMessageTimeoutW.assert_not_called()

    def test_top_down_rgb24_no_row_padding_or_alpha(self):
        self.assertEqual(sw.capture(S), bytes(range(1, 19)))
        self.assertEqual(self.api.layout, (21, 40, 3, -2, 32, 1, 0, 24, 0, None, 0))
        self.api.PrintWindow.assert_called_once_with(S.hwnd, 21, 1)
        self.api.GdiFlush.assert_called_once_with()
        self.assertEqual(self.api.SelectObject.call_args_list[-1].args, (21, 32))
        self.api.DeleteObject.assert_called_once_with(31)
        self.api.DeleteDC.assert_called_once_with(21)
        self.api.CloseHandle.assert_called_once_with(10)
        self.api.SendMessageTimeoutW.assert_not_called()

    def test_allocation_and_drawing_failures_do_not_leak_handles(self):
        for method, result in (("CreateCompatibleDC", None), ("CreateDIBSection", 0),
                               ("SelectObject", 0), ("PrintWindow", 0), ("GdiFlush", 0)):
            api = self.loader.return_value = Fake()
            with patch.object(api, method, return_value=result), self.assertRaises(sw.SurfaceError):
                sw.capture(S)
            api.CloseHandle.assert_called_once_with(10)
            self.assertEqual(api.DeleteDC.call_count, int(method != "CreateCompatibleDC"))
            self.assertEqual(api.DeleteObject.call_count,
                             int(method not in ("CreateCompatibleDC", "CreateDIBSection")))

    def test_blank_unpainted_or_flat_surface_rejected(self):
        for raw in (bytes(24), b"\x10\x20\x30\x00" * 6):
            self.api.PrintWindow.side_effect = lambda *_: setattr(self.api.pixels, "raw", raw) or 1
            with self.assertRaises(sw.SurfaceError):
                sw.capture(S)
        self.assertEqual(self.api.DeleteObject.call_count, 2)

    def test_recheck_immediately_before_print_and_after_resize(self):
        def before(_):
            self.api.created += 1
            return 21
        self.api.CreateCompatibleDC.side_effect = before
        with self.assertRaises(sw.SurfaceError):
            sw.capture(S)
        self.api.PrintWindow.assert_not_called()
        self.api.created, self.api.CreateCompatibleDC.side_effect = S.created_100ns, None

        def during(*args):
            self.api.width += 1
            return self.api.paint(*args)
        self.api.PrintWindow.side_effect = during
        with self.assertRaises(sw.SurfaceError):
            sw.capture(S)
        self.assertEqual(self.api.DeleteDC.call_count, 2)

    def test_key_requires_two_literal_approvals(self):
        for approval in (False, 1, None, "yes"):
            for flag in APPROVED:
                with self.assertRaises(sw.SurfaceError):
                    sw.key(S, **dict(APPROVED, **{flag: approval}))
        self.loader.assert_not_called()

    def test_assignment_cancelled_during_binding_never_sends_or_captures(self):
        stopped = Mock(side_effect=ValueError("retired"))
        with self.assertRaises(sw.SurfaceError):
            sw.key(S, guard=stopped, **APPROVED)
        with self.assertRaises(sw.SurfaceError):
            sw.capture(S, guard=stopped)
        self.assertEqual(stopped.call_count, 2)
        self.api.SendMessageTimeoutW.assert_not_called()
        self.api.PrintWindow.assert_not_called()

    def test_one_escape_pair_only(self):
        self.assertIsNone(sw.key(S, **APPROVED))
        self.assertEqual([a.args[:6] for a in self.api.SendMessageTimeoutW.call_args_list],
                         [(S.hwnd, 0x100, 0x1B, 0x10001, 0x23, 250),
                          (S.hwnd, 0x101, 0x1B, 0xC0010001, 0x23, 250)])
        self.api.PrintWindow.assert_not_called()

    def test_no_keyup_to_replacement_or_newly_interactive_desktop(self):
        for attr, changed in (("pid", 99), ("tid", 88), ("created", 17), ("active", 1),
                              ("path", r"D:\New\SwgClient_r.exe"), ("height", 1)):
            api = self.loader.return_value = Fake()
            api.SendMessageTimeoutW.side_effect = lambda *_: setattr(api, attr, changed) or 1
            with self.assertRaises(sw.SurfaceError):
                sw.key(S, **APPROVED)
            self.assertEqual(api.SendMessageTimeoutW.call_count, 1)
            api.CloseHandle.assert_called_once_with(10)

    def test_timeouts_and_errors_fail_after_single_release_attempt(self):
        for responses in ([0, 1], [1, 0], [OSError(), 1], [1, OSError()]):
            api = self.loader.return_value = Fake()
            api.SendMessageTimeoutW.side_effect = responses
            with self.assertRaises(sw.SurfaceError):
                sw.key(S, **APPROVED)
            self.assertEqual([a.args[1] for a in api.SendMessageTimeoutW.call_args_list],
                             [0x100, 0x101])

    def test_cleanup_failure_invalidates_successful_capture(self):
        for method in ("DeleteObject", "DeleteDC", "CloseHandle"):
            with patch.object(self.api, method, return_value=0), self.assertRaises(sw.SurfaceError):
                sw.capture(S)


class LoaderTests(unittest.TestCase):
    def test_non_windows_and_wine_fail_without_gui_dll(self):
        with patch.object(sw, "sys", SimpleNamespace(platform="darwin")), \
                patch.object(c, "WinDLL", create=True) as load:
            self.assertIs(sw.validate(S), False)
            load.assert_not_called()
        with patch.object(sw, "sys", SimpleNamespace(platform="win32")), \
                patch.object(c, "WinDLL", create=True, return_value=SimpleNamespace(wine_get_version=1)) as load:
            self.assertIs(sw.validate(S), False)
            load.assert_called_once_with("ntdll.dll")

    def test_explicit_pointer_width_abi_with_mock_dlls(self):
        with patch.object(sw, "sys", SimpleNamespace(platform="win32")), \
                patch.object(c, "WinDLL", create=True, side_effect=[SimpleNamespace(), Mock(), Mock(), Mock()]):
            api = sw._native()
            self.assertIs(api.OpenProcess.restype, c.c_void_p)
            self.assertIs(api.SendMessageTimeoutW.restype, c.c_ssize_t)
            self.assertEqual(len(api.GetProcessTimes.argtypes), 5)
            self.assertEqual(c.sizeof(sw._Header), 40)
            self.assertEqual(c.sizeof(sw._Rect), 16)


if __name__ == "__main__":
    unittest.main()
