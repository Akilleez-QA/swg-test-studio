"""Single-use private enrollment primitive for an already admitted C766 assignment.

The supervisor reserves one QA slot and the actual deployment before calling.
No existing actor is ever selected. A fresh roster confirms creation only.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import time

from swg_test_studio import parity
from swg_test_studio.pull_board import fingerprint, require
from fresh_requirements import requirements

WORKER = Path(__file__).with_suffix(".mjs")
ERR = "Fresh QA enrollment is unavailable."
_RE = re.compile
_SLOT = _RE(r"qa(?:0[1-9]|10)")
_HASH = _RE("[0-9a-f]{64}")
_ALLOWED = {
    "blocked": {"expired","library","login","account-not-empty","account-mismatch","galaxy",
                "permission","authentication","unsupported","login-denied","login-offline",
                "login-invalid","login-version","login-rejected","login-closed","login-incomplete",
                "login-protocol","login-cancelled","login-unexpected"},
    "uncertain": {"network","protocol","roster","peer","timeout","storage"},
    "rejected": {"creation-refused"},
}


def _envelope(t, *, role=False):
    fields = {"id","slot","tester","attempt","generation","build","setup","expires","profession"}
    full = fields | {"authorization_sha","recipe","board"}
    allowed = (full | {"role"},) if role else (fields,full)
    require(type(t) is dict and set(t) in allowed
            and _SLOT.fullmatch(t["slot"])
            and t["tester"] in ("W2","W3","W7","W8")
            and re.fullmatch("[a-f0-9]{32}",t["attempt"]) and int(t["attempt"],16)
            and all(_HASH.fullmatch(t[k]) and int(t[k],16) for k in ("setup","generation","build"))
            and type(t["expires"]) is int and t["expires"] > time.time(),ERR)
    if "recipe" in t:
        require(_HASH.fullmatch(t["authorization_sha"])
                and int(t["authorization_sha"],16) and Path(t["board"]).is_absolute(),ERR)


def _ticket(t):
    _envelope(t)
    plan=requirements(t["id"], dict(tester=t["tester"]))
    require(t["profession"]==plan["setup"]["profession"]
            and ("recipe" not in t or t["recipe"]==plan["recipe"]),ERR)


def _exclusive(fd,leaf,value):
    data = json.dumps(value,separators=(",",":"),sort_keys=True).encode("ascii")+b"\n"
    handle = os.open(leaf,os.O_EXCL|os.O_CREAT|os.O_NOFOLLOW|os.O_WRONLY,0o600,dir_fd=fd)
    with os.fdopen(handle,"wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(handle)
        st = os.fstat(handle)
        require(stat.S_IMODE(st.st_mode)==0o600 and st.st_nlink==1 and st.st_size==len(data)
                and os.path.samestat(st,os.stat(leaf,dir_fd=fd,follow_symlinks=False)),ERR)
    os.fsync(fd)


def local_route(node):
    """In the actual operator context, before consuming a signed assignment."""
    try:
        out = subprocess.run([node,str(WORKER),"--local-route"],stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=5,
                             env={},cwd=WORKER.parent,check=True)
    except (subprocess.SubprocessError,OSError):
        raise ValueError("local-udp-unavailable") from None
    require(out.stdout!=b"denied","local-udp-denied")
    require(out.stdout==b"ready","local-udp-unavailable")


def _invoke(library,data):
    try:
        lib = Path(library).resolve(strict=True)
        require(all(hashlib.sha256((lib/name).read_bytes()).hexdigest()==h
                    for name,h in parity.HASHES.items()),ERR)
        node = parity.runtime()
    except (ValueError, OSError, subprocess.SubprocessError):
        return dict(status="blocked", reason="library")
    t=data["ticket"]
    fields = ("profession","expires","id")
    if "role" in t:
        fields += ("role","tester","recipe")
    payload = dict(username=data["username"], name=data["name"], library=str(lib),
                   ticket={k:t[k] for k in fields})
    out = subprocess.run([node,str(WORKER)],input=json.dumps(payload).encode("ascii"),
                         stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=max(0, t["expires"]-time.time()),
                         env={},cwd=WORKER.parent,check=True)
    require(0 < len(out.stdout) <= 1024, ERR)
    return json.loads(out.stdout.decode("ascii"))


def create(ticket, private_dir, library):
    """One admitted attempt. Only public commitments leave the private owner directory."""
    _ticket(ticket)
    return _create(ticket, private_dir, library)


def _create(ticket, private_dir, library, *, anchor=None, seen=()):
    directory = Path(private_dir).absolute()
    require(directory.resolve(strict=True)==directory,ERR)
    parity.private(directory,directory=True)
    fd = os.open(directory,os.O_DIRECTORY|os.O_NOFOLLOW|os.O_RDONLY)
    slot = ticket["slot"]
    output = dict(slot=slot,attempt=ticket["attempt"])
    def verify():
        require(os.path.samestat(os.fstat(fd),parity.private(directory,directory=True).lstat()),ERR)
        if anchor is not None:
            require(os.path.samestat(anchor,os.fstat(fd)),ERR)
    try:
        verify()
        stem = slot+".create"
        for path in (slot+".json",stem,stem+".result"):
            try:
                os.stat(path,dir_fd=fd,follow_symlinks=False)
            except FileNotFoundError:
                continue
            return dict(output,status="blocked",reason="slot-exists")
        # The native CommonAPI account name cap includes the QA prefix.
        # Use the full lower-case alphanumeric alphabet without truncation.
        username = "qa" + "".join(secrets.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(13))
        if any("account_"+fingerprint(["user",username]) == row["account"] for row in seen):
            return dict(output,status="blocked",reason="account-not-empty")
        name = "".join(secrets.choice("bcdfghklmnprstvz")+secrets.choice("aeiou") for _ in range(5)).capitalize()
        private = dict(username=username,name=name,ticket=ticket)
        try:
            _exclusive(fd,stem,private)
        except FileExistsError:
            return dict(output,status="blocked",reason="slot-exists")
        verify()
        try:
            started = int(time.time()*1000)
            response = _invoke(library,private)
            verify()
            if response["status"]=="created":
                actor=response["characterId"]
                require(set(response)=={"status","characterId","verified","created_ms"} and response["verified"] is True
                        and started<=response["created_ms"]<=int(time.time()*1000)
                        and type(response["created_ms"]) is int and response["created_ms"]<ticket["expires"]*1000
                        and type(actor) is str and re.fullmatch("[1-9][0-9]{0,18}",actor)
                        and 1<int(actor)<2**63,ERR)
                profile=dict(username=username,characterId=actor,scene="tatooine")
                require(all("actor_"+fingerprint(["object",actor]) != row["actor"] for row in seen),ERR)
                _exclusive(fd,slot+".json",profile)
                output.update(status="created",profile=fingerprint(profile),
                              actor="actor_"+fingerprint(["object",actor]),
                              account="account_"+fingerprint(["user",username]),
                              roster_confirmed=True,created_ms=response["created_ms"])
            else:
                require(set(response)=={"status","reason"} and
                        response["reason"] in _ALLOWED[response["status"]],ERR)
                output.update(response)
        except (ValueError,KeyError,TypeError,OverflowError,UnicodeError):
            output.update(status="uncertain",reason="protocol")
        except subprocess.TimeoutExpired:
            output.update(status="uncertain",reason="timeout")
        except (subprocess.SubprocessError,OSError):
            output.update(status="uncertain",reason="peer")
        try:
            verify()
            _exclusive(fd,stem+".result",output)
            verify()
        except (ValueError,OSError):
            return dict(slot=slot,attempt=ticket["attempt"],status="uncertain",reason="storage")
        return output
    finally:
        os.close(fd)
