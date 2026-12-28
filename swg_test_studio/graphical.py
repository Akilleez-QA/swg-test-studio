"""Per-window RGB assertions. Mac capture is strictly read-only."""
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

from . import render, surface
from .actions import require, sha
from .model import exact, loads
from .store import read_json, write_json


def digest(data):
    return hashlib.sha256(data).hexdigest()


def surface_id(binding):
    return digest(json.dumps(binding, sort_keys=True, separators=(",", ":")).encode())


def check(options, row, case):
    binding = options["binding"]
    require(isinstance(binding, dict) and surface_id(binding) == row["surface"] and
            sha(row["input"]) and sha(row["panel"]) and options["surface_approved"] is True and
            all(type(row[k]) is int and row[k] == 0 for k in ("keys_down","buttons_down","pending")),
            "Need an approved, idle, dedicated graphical surface")
    platform = options["platform"]
    if platform == "win32":
        exact(binding, surface.Surface.__annotations__, "Windows surface")
        require(surface._valid(surface.Surface(**binding)), "Need dedicated Windows desktop and client")
    else:
        exact(binding, ("pid","window","launch_ms","executable","title_sha256","width","height"), "Wine surface")
        require(platform == "mac" and case == "capture" and sha(binding["title_sha256"]) and
                all(type(binding[k]) is int and binding[k] > 0 for k in ("pid","window","launch_ms")) and
                isinstance(binding["executable"], str) and binding["executable"].startswith("/") and
                Path(binding["executable"]).name.lower() in ("wine","wine64","wine-preloader","wine64-preloader"),
                "Only scoped Mac Wine window capture is allowed")
    require((case == "capture" and options["overlay_approved"] is False and options["overlay_sha256"] is None)
            or (case == "escape" and platform == "win32" and options["overlay_approved"] is True
                and sha(options["overlay_sha256"]) and options["overlay_sha256"] != row["panel"]),
            "Input requires a dedicated native desktop and two approved references")
    require(all(type(binding[k]) is int and 64 <= binding[k] <= 4096 for k in ("width","height"))
            and render._bounds(binding["width"], binding["height"], options["region"]), "Invalid client area")
    require(render._integers(options["tolerance"], 3) and all(0 <= c <= 255 for c in options["tolerance"])
            and type(options["max_same"]) is int and type(options["min_changed"]) is int
            and 0 <= options["max_same"] < options["min_changed"] <=
            options["region"][2] * options["region"][3], "Invalid panel sensitivity")


def read_bytes(path, expected, limit):
    require(sha(expected) and not path.is_symlink() and path.is_file(), "Missing approved data")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit and digest(data) == expected, "Data differs from approval")
    return data


def swift(data, *, offline=False, guard=lambda: None):
    require(sys.platform == "darwin", "Mac capture or Apple image decoder required")
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "window"
        subprocess.run(["/usr/bin/xcrun", "swiftc", "-parse-as-library", "-target",
                        platform.machine()+"-apple-macos14", "-module-cache-path", str(Path(tmp) / "cache"),
                        str(Path(__file__).with_name("window.swift")), "-o", str(exe)],
                       check=True, timeout=120, capture_output=True)
        guard()
        args = [str(exe)] + (["decode"] if offline else [])
        return subprocess.run(args, input=data, capture_output=True, timeout=12, check=True).stdout


def assertion(options, frame, reference, expect="same"):
    return render.compare(frame, reference, expect=expect,
        **{k:options[k] for k in ("region","tolerance","max_same","min_changed")})


def reference(binding, region, folder, sha256):
    data = read_bytes(folder / (sha256 + ".rgb"), sha256, region[2]*region[3]*3)
    return binding["width"], binding["height"], tuple(region), data


def offline(path, approval):
    """Read the tester’s already-approved window capture. No new desktop access."""
    from .parity import private
    private(path.parent, directory=True)
    data = loads(read_bytes(private(path), approval, 8192).decode())
    exact(data, ("window_only","surface","width","height","encoding","image_sha256","panel_sha256",
                 "region","tolerance","max_same","min_changed","expect"), "window receipt")
    require(data["window_only"] is True and sha(data["surface"]) and sha(data["image_sha256"]) and
            sha(data["panel_sha256"]) and data["encoding"] in ("rgb","png","jpg") and
            all(type(data[k]) is int and 0 < data[k] <= 4096 for k in ("width","height")) and
            render._bounds(data["width"],data["height"],data["region"]), "Invalid scoped frame")
    image = path.parent / (data["image_sha256"] + "." + data["encoding"])
    raw = read_bytes(private(image), data["image_sha256"], 50331648)
    if data["encoding"] != "rgb":
        signature = b"\x89PNG\r\n\x1a\n" if data["encoding"] == "png" else b"\xff\xd8\xff"
        require(raw.startswith(signature), "Image differs from declared encoding")
        raw = swift(raw, offline=True)
        require(raw[:8] == data["width"].to_bytes(4,"big") + data["height"].to_bytes(4,"big"),
                "Decoded surface dimensions differ")
        raw = raw[8:]
    private(path.parent / (data["panel_sha256"] + ".rgb"))
    approved = reference(data, data["region"], path.parent, data["panel_sha256"])
    report = assertion(data,(data["width"],data["height"],raw),approved,data["expect"])
    return dict(report, event="offline_window_review", passed=report["verdict"] == "match")


def inspect(request, folder, guard):
    opt, case, row = request["options"], request["case"], request["baseline"]
    check(opt, row, case)
    b = opt["binding"]
    target = reference(b, opt["region"], folder, row["panel"])
    win = surface.Surface(**b) if opt["platform"] == "win32" else None

    def frame():
        guard()
        rgb = surface.capture(win,guard=guard) if win else swift(json.dumps(b).encode(), guard=guard)
        guard()
        return b["width"], b["height"], rgb

    before = frame()
    if case == "capture":
        result = assertion(opt, before, target)
        return dict(result, passed=result["verdict"] == "match", input_pairs=0)
    overlay = reference(b, opt["region"], folder, opt["overlay_sha256"])
    require(assertion(opt, before, overlay)["verdict"] == "match" and
            assertion(opt, before, target, "changed")["verdict"] == "match",
            "Missing expected overlay")
    guard()
    surface.key(win, surface_approved=True, overlay_approved=True, guard=guard)
    end = time.monotonic()+5
    while time.monotonic() < end:
        time.sleep(.12)
        after = frame()
        result = assertion(opt, after, target)
        delta = assertion(opt, after, render.baseline(before, opt["region"]), "changed")
        if result["verdict"] == delta["verdict"] == "match":
            return dict(delta, passed=True, input_pairs=1)
    return dict(verdict="unconfirmed", passed=False, input_pairs=1)


def serve(folder, approval):
    """Explicit one-shot bridge on the isolated Windows side of a named assignment."""
    require(sys.platform == "win32" and sha(approval), "A native Windows operator is required")
    data = read_bytes(folder / "surface-request.json", approval, 32768)
    request = loads(data.decode())
    exact(request, ("nonce","operation","expires","options","case","baseline"), "surface request")
    require(request["options"]["platform"] == "win32" and request["case"] in ("capture","escape"),
            "Wrong surface assignment")
    armed = False
    def guard():
        if armed:
            require(all(read_json(folder / name) == claim for name in
                        ("surface-armed.json", "surface-claimed.json")), "Revoked surface claim")
        require(time.time() < request["expires"] and not (folder.parent / "cancel").exists()
                and not (folder / "stop").exists() and
                read_json(folder.parent / "owner.json")["operation"] == request["operation"] and
                (folder / "surface-request.json").read_bytes() == data, "Retired surface assignment")
    guard()
    claim = dict(nonce=request["nonce"], approved_sha256=approval)
    write_json(folder / "surface-claimed.json", claim)
    # The coordinator must still hold the actual realm lease at claim time.
    end = time.monotonic()+10
    while not (folder / "surface-armed.json").exists():
        guard()
        require(time.monotonic() < end, "Unconfirmed native claim")
        time.sleep(.05)
    armed = True
    guard()
    result = inspect(request, folder, guard)
    guard()
    write_json(folder / "surface-result.json", dict(result, **claim))
    return result
