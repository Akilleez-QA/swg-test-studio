"""Native Windows only. Run the worker on the approved, separate test desktop.

The coordinator independently binds the lease, executable build, owner, overlay
and worker lifetime. It must supervise blocking PrintWindow out of process.
No desktop switching, focus changes, global input, file access or logging.
"""
import ctypes as c
import ntpath
import re
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from types import SimpleNamespace

__all__ = ["Surface", "SurfaceError", "identity", "validate", "capture", "key"]


class SurfaceError(RuntimeError):
    """Decline use of an unavailable, unverified or changed surface."""


@dataclass(frozen=True, repr=False)
class Surface:
    hwnd: int
    pid: int
    created_100ns: int
    executable: str
    width: int
    height: int
    desktop: str


def _require(ok):
    if not ok:
        raise SurfaceError("Win32 surface unavailable or changed")


def _handle(hwnd):
    return (type(hwnd) is int and 0 < hwnd < 1 << (8 * c.sizeof(c.c_void_p))
            and 0 < (hwnd & 0xffffffff) < 0xfffffffd
            and (hwnd & 0xffffffff) != 0xffff)  # never HWND_BROADCAST


def _dedicated(name):
    return (type(name) is str and 0 < len(name) <= 255
            and name.strip() == name and name.isprintable()
            and not any(ch in name for ch in "\\/")
            and name.casefold() not in {"default", "winlogon", "screen-saver", "disconnect"})


def _valid(s):
    if type(s) is not Surface:
        return False
    path = s.executable
    return (_handle(s.hwnd) and _dedicated(s.desktop)
            and type(s.pid) is int and 0 < s.pid < 2**32
            and type(s.created_100ns) is int and 0 < s.created_100ns < 2**64
            and type(path) is str and 3 < len(path) < 32768
            and re.match(r"^[a-zA-Z]:\\", path) is not None
            and path.isprintable() and ":" not in path[2:]
            and ntpath.normpath(path) == path
            and ntpath.basename(path).lower() == "swgclient_r.exe"
            and type(s.width) is int and type(s.height) is int
            and 0 < s.width <= 8192 and 0 < s.height <= 8192
            and s.width * s.height <= 16 * 1024 * 1024)


# Explicit Win32 widths, including on a non-Windows host running mocked tests.
_H, _D, _I, _U = c.c_void_p, c.c_uint32, c.c_int32, c.c_size_t
_P = c.POINTER


class _Rect(c.Structure):
    _fields_ = [(key, _I) for key in ("left", "top", "right", "bottom")]


class _Header(c.Structure):
    _fields_ = [("size", _D), ("width", _I), ("height", _I),
                ("planes", c.c_uint16), ("bits", c.c_uint16),
                ("compression", _D), ("image", _D), ("x", _I), ("y", _I),
                ("used", _D), ("important", _D)]


def _native():
    _require(sys.platform == "win32")
    load = c.WinDLL
    _require(not hasattr(load("ntdll.dll"), "wine_get_version"))
    user, kernel, gdi = (load(name) for name in ("user32.dll", "kernel32.dll", "gdi32.dll"))
    api = SimpleNamespace()

    def bind(lib, name, result, *args):
        fn = getattr(lib, name)
        fn.argtypes, fn.restype = args, result
        setattr(api, name, fn)

    bind(kernel, "GetCurrentThreadId", _D)
    bind(kernel, "GetCurrentProcessId", _D)
    bind(kernel, "OpenProcess", _H, _D, _I, _D)
    bind(kernel, "CloseHandle", _I, _H)
    bind(kernel, "GetProcessTimes", _I, _H, *([_P(c.c_uint64)] * 4))
    bind(kernel, "QueryFullProcessImageNameW", _I, _H, _D, c.c_wchar_p, _P(_D))
    bind(kernel, "WaitForSingleObject", _D, _H, _D)
    bind(user, "GetWindowThreadProcessId", _D, _H, _P(_D))
    bind(user, "GetThreadDesktop", _H, _D)
    bind(user, "GetUserObjectInformationW", _I, _H, _I, _H, _D, _P(_D))
    bind(user, "GetAncestor", _H, _H, _D)
    bind(user, "GetClientRect", _I, _H, _P(_Rect))
    bind(user, "GetThreadDpiAwarenessContext", _H)
    bind(user, "GetWindowDpiAwarenessContext", _H, _H)
    bind(user, "AreDpiAwarenessContextsEqual", _I, _H, _H)
    for name in ("IsWindowVisible", "IsWindowEnabled", "IsIconic"):
        bind(user, name, _I, _H)
    bind(user, "PrintWindow", _I, _H, _H, _D)
    bind(user, "SendMessageTimeoutW", c.c_ssize_t, _H, _D, _U, c.c_ssize_t, _D, _D, _P(_U))
    bind(gdi, "CreateCompatibleDC", _H, _H)
    bind(gdi, "CreateDIBSection", _H, _H, _P(_Header), _D, _P(_H), _H, _D)
    bind(gdi, "SelectObject", _H, _H, _H)
    bind(gdi, "GdiFlush", _I)
    bind(gdi, "DeleteObject", _I, _H)
    bind(gdi, "DeleteDC", _I, _H)
    return api


def _check_desktop(api, tid, name):
    # GetThreadDesktop returns a borrowed handle. Never switch or activate it.
    desk = api.GetThreadDesktop(tid)
    _require(desk)
    buf = c.create_unicode_buffer(256)
    used, active = _D(), _I(1)
    _require(api.GetUserObjectInformationW(desk, 2, buf, c.sizeof(buf), c.byref(used)))
    _require(buf.value == name)
    _require(api.GetUserObjectInformationW(desk, 6, c.byref(active), c.sizeof(active),
                                            c.byref(used)))
    _require(active.value == 0)  # UOI_IO: reject the interactive input desktop


def _owner(api, hwnd):
    pid = _D()
    tid = api.GetWindowThreadProcessId(hwnd, c.byref(pid))
    _require(tid and pid.value and pid.value != api.GetCurrentProcessId())
    return tid, pid.value


@contextmanager
def _bound(hwnd, desktop, expected=None):
    try:
        _require(_handle(hwnd) and _dedicated(desktop))
        api = _native()
        tid, pid = _owner(api, hwnd)
        _require(expected is None or pid == expected.pid)
        process = api.OpenProcess(0x101000, False, pid)  # SYNCHRONIZE | QUERY_LIMITED
        _require(process)
        try:
            def read():
                _require(api.WaitForSingleObject(process, 0) == 0x102)  # WAIT_TIMEOUT
                _require(_owner(api, hwnd) == (tid, pid))
                _check_desktop(api, api.GetCurrentThreadId(), desktop)
                _check_desktop(api, tid, desktop)
                _require(api.GetAncestor(hwnd, 2) == hwnd and api.IsWindowVisible(hwnd)
                         and api.IsWindowEnabled(hwnd) and not api.IsIconic(hwnd))
                a, b = api.GetThreadDpiAwarenessContext(), api.GetWindowDpiAwarenessContext(hwnd)
                _require(a and b and api.AreDpiAwarenessContextsEqual(a, b))
                times = [c.c_uint64() for _ in range(4)]
                _require(api.GetProcessTimes(process, *(c.byref(t) for t in times)))
                buf, n = c.create_unicode_buffer(32768), _D(32768)
                _require(api.QueryFullProcessImageNameW(process, 0, buf, c.byref(n)))
                _require(0 < n.value < len(buf) and buf[n.value] == "\0")
                rect = _Rect()
                _require(api.GetClientRect(hwnd, c.byref(rect)) and rect.left == rect.top == 0)
                info = Surface(hwnd, pid, times[0].value, buf.value, rect.right, rect.bottom, desktop)
                _require(_valid(info) and (expected is None or info == expected))
                _require(api.WaitForSingleObject(process, 0) == 0x102 and _owner(api, hwnd) == (tid, pid))
                return info

            first = read()

            def recheck():
                _require(read() == first)

            yield api, first, recheck
            recheck()
        finally:
            _require(api.CloseHandle(process))
    except (AttributeError, OSError, ValueError, OverflowError, c.ArgumentError):
        raise SurfaceError("Win32 surface unavailable or changed") from None


def identity(hwnd, *, desktop) -> Surface:
    """Observe an already known HWND. Discovery never authorizes an operation."""
    with _bound(hwnd, desktop) as (_, info, _check):
        return info


def validate(expected) -> bool:
    try:
        return _valid(expected) and identity(expected.hwnd, desktop=expected.desktop) == expected
    except SurfaceError:
        return False


def _pixels(api, s, recheck, guard):
    # Only an offscreen memory DC. No reads from the desktop or window DC.
    dc = api.CreateCompatibleDC(None)
    _require(dc)
    bitmap = None
    try:
        address = _H()
        size = s.width * s.height * 4
        header = _Header(c.sizeof(_Header), s.width, -s.height, 1, 32, 0, size)
        bitmap = api.CreateDIBSection(dc, c.byref(header), 0, c.byref(address), None, 0)
        _require(bitmap and address.value)
        old = api.SelectObject(dc, bitmap)
        _require(old and old != _H(-1).value)
        try:
            c.memset(address, 0, size)
            recheck()
            guard()
            _require(api.PrintWindow(s.hwnd, dc, 1))  # PW_CLIENTONLY
            _require(api.GdiFlush())
            recheck()
            raw = c.string_at(address, size)
        finally:
            _require(api.SelectObject(dc, old) == bitmap)
    finally:
        try:
            _require(api.DeleteDC(dc))
        finally:
            if bitmap:
                _require(api.DeleteObject(bitmap))
    rgb = bytearray(s.width * s.height * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = raw[2::4], raw[1::4], raw[0::4]
    _require(rgb.count(rgb[:3]) != s.width * s.height)
    return bytes(rgb)


def capture(expected, *, guard=lambda: None) -> bytes:
    """Capture packed top-down RGB24. The caller must verify the rendered panel."""
    _require(_valid(expected))
    with _bound(expected.hwnd, expected.desktop, expected) as (api, info, recheck):
        return _pixels(api, info, recheck, guard)


def key(expected, *, surface_approved, overlay_approved, guard=lambda: None) -> None:
    """One Escape pair only. Any partial dispatch requires independent reconciliation."""
    _require(surface_approved is True and overlay_approved is True and _valid(expected))
    with _bound(expected.hwnd, expected.desktop, expected) as (api, info, recheck):
        def send(message, bits):
            result = _U()
            # SMTO_BLOCK | SMTO_ABORTIFHUNG | SMTO_ERRORONEXIT, bounded per message.
            return api.SendMessageTimeoutW(info.hwnd, message, 0x1B, bits,
                                           0x23, 250, c.byref(result))

        recheck()
        guard()
        try:
            down = send(0x0100, 0x00010001)
        finally:
            # A timeout may mean down was delivered. Never release to a replacement.
            recheck()
            up = send(0x0101, 0xC0010001)
        _require(down and up)
