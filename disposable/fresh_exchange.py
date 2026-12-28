"""C766 private setup channel. No account selection or game commands.

The signed supervisor authenticates ticket and birth, including both original
signatures, and rechecks occupancy, deployment and authorization in guard().
All returned dictionaries are private. Only digests are public commitments.
"""
from copy import deepcopy
from hashlib import sha256
import inspect
import json
import math
import os
from pathlib import Path
import re
import secrets
from threading import Lock
import time

from fresh_requirements import requirements
import fresh_volume as volume220
import fresh_volume as volume_ops
from swg_test_studio.model import loads
from swg_test_studio.pull_board import fingerprint, require

NATIVE = "4b785474b73291f98bab68e6987b63dd3abb91c006884e4ed31e8062b12f7755"
ERR = "Unverified disposable QA setup. Preserve this operation without replay."
# Only named public server reasons may leave the private evidence channel.
_REASONS = frozenset("""
ordinary-authority ordinary-inactive ordinary-privilege ordinary-world ordinary-state
ordinary-attached ordinary-conflict ordinary-busy ordinary-posture ordinary-combat
ordinary-condition ordinary-immunity relogin arm arm-drift base-expertise certification
clock collision contended cooldown creation-proof crystal deficit deficit-drift destination
encounter encounter-pose equipment existing-ranks expertise expertise-grant external
factory fixture-id fixture-owner flurry free-hand fresh full-drift glove-eligibility
gloves higher-rank imperial jedi-fresh jedi-hands jedi-level jedi-phase jedi-pools
jedi-starter line-control line-setup maxima medic-command medic-effect medic-level
medic-pools medic-rates medic-road modifiers-unavailable move-spent new-crystal new-saber
npc-hate npc-row npc-state ordinary other-rank overlap palace-approach palace-eligibility
permit-drift place pool-modifier pre-cast-drift read-actor read-binding read-expired
read-position ready-drift record record-drift regen road-boxes road-inputs roadmap
saber-source saber-state scope scout-level scout-phase scout-role scout-row scout-space
socket starter starter-medic timer tuning window window-proof write yaw unavailable
""".split())
# A803 only narrows a terminal reason on the existing channel. It confers
# no activation authority and cannot turn a hold into a ready response.
_JEDI_FIELDS = ("template", "novice", "skill02", "skill03", "working03",
                "strike", "type", "alignment", "buff", "stance")
_JEDI_HOLDS = {
    channel: frozenset(f"jedi-{step}-{field}" for step in steps for field in _JEDI_FIELDS)
    for channel, steps in (("setup", ("start", "jedi-level", "arriving", "crystal", "target")),
                           ("bonus", ("arm",)))
}
# C838 emits these two more precise terminal reasons only during setup.
_JEDI_HOLDS["setup"] |= {"jedi-arriving-focus-command", "jedi-arriving-focus-toggle"}
_PREDECESSORS = {
    "1ee452346e90069e9558ec9e3ca99ef43bd491f569b0610974ff5b0aacb80749",
    "1e7ffa751a0a6872139f96852bc20a091d137c32ef3bf972315a2bb0bc8b3618",
}
_CONTEXT = "colima-swg-parity"
_COMMAND = ["docker", "--context", _CONTEXT, "exec", "-i", "swg-build", "python3", "-B", "-I", "-S", "-"]
_ENVELOPE = set("status recipe actor attempt generation nonce request_sha observed_ms".split())
_TICKET = set("board id slot tester attempt generation build setup expires profession authorization_sha recipe".split())
_BIRTH = set("status slot attempt profile actor account roster_confirmed created_ms creation_receipt_sha".split())


def _check(condition):
    require(condition, ERR)


def _sha(s):
    return sha256(s.encode("ascii")).hexdigest()


def _hex(s, n=64):
    return type(s) is str and re.fullmatch("[0-9a-f]{%d}" % n, s) and int(s, 16)


def _id(s):
    return type(s) is str and re.fullmatch("[1-9][0-9]{0,18}", s) and 1 < int(s) < 2**63


def _ms():
    return int(time.time() * 1000)


def _validate(t, p, b):
    _check(type(t) is dict and set(t) == _TICKET and type(b) is dict and set(b) == _BIRTH
           and type(p) is dict and set(p) == {"username", "characterId", "scene"})
    plan = requirements(t["id"], dict(tester=t["tester"], recipe=t["recipe"]))
    return _validate_owner(t,p,b,plan,plan["setup"]["profession"])


def _validate_owner(t,p,b,plan,profession):
    _check(t["profession"] == profession and t["build"] == NATIVE
           and type(t["board"]) is str and Path(t["board"]).is_absolute()
           and _hex(t["attempt"], 32) and all(_hex(t[k]) for k in ("authorization_sha", "setup", "generation"))
           and t["generation"] not in _PREDECESSORS
           and type(t["slot"]) is str and re.fullmatch("qa(?:0[1-9]|10)", t["slot"])
           and type(t["expires"]) is int and t["expires"] * 1000 > _ms())
    _check(_id(p["characterId"]) and p["scene"] == plan["scene"] and type(p["username"]) is str
           and re.fullmatch("qa[0-9a-z]{13}", p["username"])
           and b["slot"] == t["slot"] and b["attempt"] == t["attempt"] and b["status"] == "created"
           and b["roster_confirmed"] is True and b["profile"] == fingerprint(p)
           and b["actor"] == "actor_" + fingerprint(["object", p["characterId"]])
           and b["account"] == "account_" + fingerprint(["user", p["username"]])
           and type(b["created_ms"]) is int and 10**12 <= b["created_ms"] < 10**13
           and 0 <= _ms() - b["created_ms"] <= 120000 and _hex(b["creation_receipt_sha"])
           and b["creation_receipt_sha"] != t["authorization_sha"])
    return plan


# Fixed Python 3.6 child. Inputs below are generated by Exchange, never a caller
# selected filename, path, arbitrary script or request. Pin both directories.
_CHILD = r'''
def exclusive_rename():
    # E346 verified Linux ABI and header check for the older operator libc.
    # Never emulate no-replace by checking existence or by adding a second link.
    import errno,sys
    def unavailable(reason):
        raise OSError(errno.ENOTSUP,"unsupported-"+reason) from None
    try:
        import ctypes
        libc=ctypes.CDLL(None,use_errno=True)
    except (ImportError,OSError):
        unavailable("ctypes")

    def verify_header(path,number):
        # Fixed Linux UAPI paths only. No compiler, shell or chmod.
        handle=os.open("/",os.O_RDONLY|os.O_NOFOLLOW|os.O_DIRECTORY)
        try:
            for component in path.split("/"):
                s=os.fstat(handle)
                _need(stat.S_ISDIR(s.st_mode) and s.st_uid==0 and not (s.st_mode&0o022))
                leaf=component.endswith(".h")
                new=os.open(component,os.O_RDONLY|os.O_NOFOLLOW|
                            (os.O_NONBLOCK if leaf else os.O_DIRECTORY),dir_fd=handle)
                os.close(handle)
                handle=new
            s=os.fstat(handle)
            _need(stat.S_ISREG(s.st_mode) and s.st_uid==0 and not (s.st_mode&0o022)
                  and 0<s.st_size<=262144)
            with os.fdopen(handle,"rb",closefd=False) as stream:
                data=stream.read(262145)
            after=os.fstat(handle)
            _need(len(data)==s.st_size==after.st_size and s.st_ctime_ns==after.st_ctime_ns)
            definitions=[line for line in data.splitlines() if
                         re.match(rb"\s*#\s*(?:define|undef)\s+__NR_renameat2\b",line)]
            _need(len(definitions)==1 and re.fullmatch(rb"\s*#\s*define\s+__NR_renameat2\s+"+
                  str(number).encode("ascii")+rb"\s*",definitions[0]))
        finally:
            os.close(handle)

    signature=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint]
    if sys.platform=="linux":
        machine=os.uname().machine
        if not (os.name=="posix" and machine in ("x86_64","aarch64")
                and sys.byteorder=="little" and sys.maxsize==2**63-1
                and ctypes.sizeof(ctypes.c_long)==ctypes.sizeof(ctypes.c_void_p)==8
                and ctypes.sizeof(ctypes.c_int)==ctypes.sizeof(ctypes.c_uint)==4):
            unavailable("abi")
        move,exclusive=getattr(libc,"renameat2",None),1
    elif sys.platform=="darwin":
        move,exclusive=getattr(libc,"renameatx_np",None),4
    else:unavailable("platform")
    if move is not None:
        move.argtypes=signature
        move.restype=ctypes.c_int
    else:
        if sys.platform!="linux":unavailable("symbol")
        call=getattr(libc,"syscall",None)
        if call is None:unavailable("symbol")
        number,paths={
            "x86_64":(316,("usr/include/x86_64-linux-gnu/asm/unistd_64.h","usr/include/asm/unistd_64.h")),
            "aarch64":(276,("usr/include/asm-generic/unistd.h","usr/include/aarch64-linux-gnu/asm-generic/unistd.h"))
        }[machine]
        for path in paths:
            try:
                verify_header(path,number)
                break
            except FileNotFoundError:continue
            except Exception:unavailable("header")
        else:unavailable("header")
        call.argtypes=[ctypes.c_long]
        call.restype=ctypes.c_long
        def move(source_dir,source,target_dir,target,option):
            _need(option==1)
            return call(number,ctypes.c_int(source_dir),ctypes.c_char_p(source),
                        ctypes.c_int(target_dir),ctypes.c_char_p(target),ctypes.c_uint(1))
    return move,exclusive

def exchange(target, actor, op, binding, permit, proof, phase, prior, arm, serial, last):
    _need(op in ("begin", "arm", "poll", "end") and re.fullmatch("[1-9][0-9]{0,18}", actor))
    recipe = permit.split("|")[2]
    combo = recipe in ("burst400","cache68imperial","cache68rebel")
    _need(permit.split("|")[3] == actor)
    if combo:
        _need(serial in (0,1) and (not serial or recipe=="burst400"))
        if recipe=="burst400":
            order = ("setup","inside","endin","outside","endout") if serial else (
                     "setup","inside","goin","endin","outside","goout","endout")
        else:
            order = ("setup","cave","return")
        _need((phase in order or phase=="approach" and recipe.startswith("cache68")) and op!="end")
    else:
        _need(phase in ("setup","cast","bonus","read"))
    _need(os.path.realpath(target["cwd"]) == target["cwd"])
    os.chdir(target["cwd"])
    root = os.stat(".")
    _need([root.st_dev, root.st_ino, os.geteuid()] == [target[k] for k in ("dev","ino","uid")])
    now = int(time.time() * 1000)
    if phase == "read":
        _need(permit.split("|")[2] == "palace77" and 1 <= serial <= 2048)
        _need(0 <= now - json.loads(prior)["observed_ms"] < 900000)
    else:
        _need(int(permit.split("|")[9]) <= now < int(permit.split("|")[10]))
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY
    name = "studioAuto766"
    if op == "begin":
        try: os.mkdir(name, 0o700)
        except FileExistsError: pass
    outer = os.open(name, flags)
    _directory(name, outer)
    if op == "begin":
        _need(binding is None and phase == "setup")
        os.mkdir(actor, 0o700, dir_fd=outer)
    inner = os.open(actor, flags, dir_fd=outer)
    fcntl.flock(inner, fcntl.LOCK_EX | fcntl.LOCK_NB)
    def identity():
        st = os.fstat(inner)
        _need(stat.S_IMODE(st.st_mode) == 0o700 and
              os.path.samestat(st, os.stat(actor, dir_fd=outer, follow_symlinks=False)))
        return _directory(name,outer) + _identity(st)
    stamp = identity()
    _need(op == "begin" or binding == stamp)
    def read(leaf):
        return _read(inner,leaf)[0]
    cutoff = (json.loads(prior)["observed_ms"]+900000 if phase=="read"
              else int(permit.split("|")[10]))
    def incoming(leaf,expected=None):
        # a766Once opens CREATE_NEW, then writes up to 4096 bytes. Stay on
        # the original inode through an incomplete write, never a replacement.
        try:
            before = os.stat(leaf, dir_fd=inner, follow_symlinks=False)
        except FileNotFoundError:
            return None
        first = _file(before)
        limit = time.monotonic()+1
        fd = os.open(leaf,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=inner)
        with os.fdopen(fd,"rb",buffering=0) as f:
            previous = ""
            while True:
                _need(time.monotonic()<limit and int(time.time()*1000)<cutoff)
                version = _file(os.fstat(fd))
                _need(version[:2]==first[:2] and first[2]<=version[2]<=4096)
                f.seek(0)
                data = f.read(version[2]).decode("ascii")
                _need(len(data)==version[2] and data.startswith(previous))
                if expected is not None:
                    _need(expected.startswith(data))
                    complete = data==expected
                else:
                    _need(not data or data.startswith("{") and "\n" not in data and "\r" not in data)
                    complete = data.endswith("}")
                if complete:
                    _need(_file(os.fstat(fd))==version==
                          _file(os.stat(leaf,dir_fd=inner,follow_symlinks=False)))
                    return data
                _need(len(data)<4096 and identity()==stamp)
                previous,first = data,version
                time.sleep(.01)

    def publish(leaf, body):
        # The server can see only complete, exclusive leaves.
        _need(identity() == stamp and leaf in ("creation.proof","request.permit","cast.arm","bonus.arm",
                                               "read.%d.arm" % serial,"read.end") or
              combo and identity()==stamp and (
              phase in ("inside","outside","cave","return") and leaf==phase+".arm"
              or phase=="approach" and leaf=="read.%d.arm"%(len(last)+1)))
        move,exclusive = exclusive_rename()
        temp = ".a766-" + os.urandom(16).hex()
        fd = os.open(temp, os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW, 0o600, dir_fd=outer)
        with os.fdopen(fd, "wb") as out:
            out.write(body.encode("ascii"))
            out.flush()
            os.fsync(fd)
            _file(os.fstat(fd))
            _need(os.path.samestat(os.fstat(fd), os.stat(temp,dir_fd=outer,follow_symlinks=False)))
            _need(identity()==stamp and int(time.time()*1000)<cutoff)
            _need(move(outer,temp.encode("ascii"),inner,leaf.encode("ascii"),exclusive)==0)
            _need(_file(os.fstat(fd))==_file(os.stat(leaf,dir_fd=inner,follow_symlinks=False)))
        os.fsync(outer)
        os.fsync(inner)
        _need(read(leaf) == body)
    initial = {"creation.proof","request.permit"}
    if op == "begin":
        _need(not os.listdir(inner))
        publish("creation.proof",proof)
        publish("request.permit",permit)
        _need(set(os.listdir(inner)) == initial)
    _need(read("creation.proof") == proof and read("request.permit") == permit)
    if combo:
        # Re-read every exact predecessor under this owner's directory lock.
        # Only the Medic receives observer-ready markers. A marker may race
        # the paired ready read. It must still be verified before dispatch.
        if op=="begin":
            return [stamp,None,False]
        expected=set()
        for old in order[:order.index("cave" if phase=="approach" else phase)]:
            expected.add(old+".json")
            if old=="setup":
                expected.add("setup.used")
            elif old in ("cave","return","inside","outside"):
                expected.update((old+".arm",old+".used"))
        _need(isinstance(prior,dict) and set(prior)==expected)
        def history():
            _need(identity()==stamp and read("creation.proof")==proof and read("request.permit")==permit)
            for leaf in prior:
                _need(read(leaf)==prior[leaf])
        history()
        if recipe.startswith("cache68"):
            _need(isinstance(last,list) and len(last)<=2048)
            if phase=="setup":
                _need(not last)
            else:
                def sha(v):return hashlib.sha256(v.encode("ascii")).hexdigest()
                def read_arm(n):
                    return "|".join(("A766",sha(permit),permit.split("|")[7],sha(prior["setup.json"]),str(n)))
                for n,digest in enumerate(last,1):
                    stem="read.%d."%n
                    _need(read(stem+"arm")==read_arm(n) and sha(read(stem+"json"))==digest)
                    expected.update((stem+"arm",stem+"json"))
                if phase=="approach":
                    serial=len(last)+1
                    _need(serial<=2048 and arm==read_arm(serial))
                    stem="read.%d."%serial
                    active=initial | expected
                    if op=="arm":
                        _need(set(os.listdir(inner))==active)
                        publish(stem+"arm",arm)
                        return [stamp,None,False]
                    _need(op=="poll" and read(stem+"arm")==arm)
                    active.add(stem+"arm")
                    _need(active<=set(os.listdir(inner))<=active|{stem+"json"})
                    raw=incoming(stem+"json")
                    _need(identity()==stamp and read("setup.json")==prior["setup.json"])
                    return [stamp,raw,False]
                _need(len(last)>0)
        initial.update(expected)
        # Both participants retain the same twelve private intermediate
        # steps. Accept only a contiguous verified prefix during a poll.
        burst=recipe=="burst400" and phase!="setup"
        snapshot=set(os.listdir(inner))
        pins=[]
        if burst:
            leaves,pins=chain838(snapshot,phase,serial,permit,arm,prior,last,read,incoming)
            initial.update(leaves)
        gated=phase in ("inside","outside","cave","return")
        result=phase+".json"
        if gated:
            _need(arm and len(arm)<=2048 and "|" in arm)
            name_arm=phase+".arm"
            if op=="arm":
                _need(set(os.listdir(inner))==initial)
                publish(name_arm,arm)
                return [stamp,None,False]
            _need(read(name_arm)==arm)
            initial.add(name_arm)
        _need(op=="poll")
        names=snapshot
        allowed=initial|{result}
        if gated or phase=="setup":
            used=phase+".used"
            allowed.add(used)
        if phase in ("inside","outside") and not serial:
            allowed.add("goin.json" if phase=="inside" else "goout.json")
        _need(initial<=names<=allowed)
        consumed=not (gated or phase=="setup")
        if not consumed and used in names:
            literal=arm if gated else permit
            _need(incoming(used,literal)==literal)
            consumed=True
        raw=incoming(result) if result in names else None
        if raw is not None:
            _need(consumed and 0<len(raw)<=4096)
        history()
        if gated:_need(read(name_arm)==arm)
        return [stamp,raw,consumed,pins] if burst else [stamp,raw,consumed]
    if phase != "setup":
        initial.update(("setup.used","setup.json"))
        _need(read("setup.used") == permit and read("setup.json") == prior and prior and arm)
        if phase == "read":
            _need(read("read.end") is None)
            prev = serial if op == "end" else serial-1
            if prev:
                actual = read("read.%d.json" % prev)
                _need(actual and hashlib.sha256(actual.encode("ascii")).hexdigest() == last)
            if op == "end":
                _need(arm == hashlib.sha256(prior.encode("ascii")).hexdigest())
                publish("read.end", arm)
                return [identity(),None,False]
            phase = "read.%d" % serial
        leaf = phase + ".arm"
        if op == "arm":
            # The server may have closed this channel before receiving its
            # arm. A terminal response never authorizes a new publication.
            closed = incoming(phase+".json")
            if closed is not None:
                _need(read(leaf) is None and read(phase+".used") is None and identity() == stamp)
                if not phase.startswith("read."):
                    _need(set(os.listdir(inner)) == initial | {phase+".json"})
                return [stamp,closed,False]
            if not phase.startswith("read."): _need(set(os.listdir(inner)) == initial)
            publish(leaf,arm)
        _need(read(leaf) == arm)
        initial.add(leaf)
    else:
        _need(op != "arm" and prior is None and arm is None)
    response, consumed = None, False
    if op == "poll" and phase.startswith("read."):
        response = incoming(phase+".json")
    elif op == "poll":
        used, result = phase+".used", phase+".json"
        names = set(os.listdir(inner))
        _need(initial <= names <= initial | {used,result})
        if used in names:
            expected = permit if phase == "setup" else arm
            _need(incoming(used,expected) == expected)
            consumed = True
        if result in names:
            _need(consumed or phase != "setup")
            response = incoming(result)
            _need(response and set(os.listdir(inner))==names and (not consumed or read(used)==expected))
    if response is not None:
        _need(read("request.permit")==permit and read("creation.proof")==proof)
        if phase!="setup":
            _need(read("setup.used")==permit and read("setup.json")==prior and read(leaf)==arm)
    _need(identity() == stamp)
    return [stamp,response,consumed]
'''


def _program(payload):
    # Reuse the private file checks without importing the package into the child.
    source = "import os, stat, time, fcntl, json, re, hashlib\n_LIMIT=16384\n"
    for f in (volume_ops._need, volume_ops._identity, volume_ops._directory, volume_ops._file, volume_ops._read):
        source += inspect.getsource(f) + "\n"
    if payload and payload[4].split("|")[2]=="burst400":
        from burst_chain838 import chain838
        source += inspect.getsource(chain838) + "\n"
    encoded = json.dumps(payload, ensure_ascii=True, allow_nan=False)
    return (source + _CHILD + "\nprint(json.dumps(exchange(*json.loads(" + ascii(encoded) + "))))\n").encode()


def _numbers(row, keys):
    return all(type(row[k]) in (float, int) and math.isfinite(row[k]) for k in keys)


def _ints(row, keys):
    return all(type(row[k]) is int for k in keys)


def _medic(row, prior):
    keys = {"health", "max_health", "action", "max_action", "level"}
    rates = {"health_regen", "action_regen"}
    flags = {"cleanModifiers", "noSickness", "cooldownReady", "uncontended"}
    _check(set(row) == _ENVELOPE | keys | rates | flags | {"profession", "command", "expertise"}
           and all(row[k] is True for k in flags)
           and _ints(row, keys) and _numbers(row, rates) and all(row[k] >= 0 for k in rates)
           and row["level"] == 26
           and row["command"] == "me_reckless_stimulation_1" and row["profession"] == "medic_1a"
           and row["expertise"] == "expertise_me_reckless_stimulation_1"
           and row["health"] == row["max_health"] > 1100 and row["max_action"] > 1200
           and row["max_action"] - row["action"] == (1200 if prior else 0))
    if prior:
        _check(row["max_action"] == prior["max_action"] and row["max_health"] == prior["max_health"]
               and row["health_regen"] == row["action_regen"] == 0)


def _jedi(row, prior):
    from fresh_site import site664
    flags = {"legalNpc", "weaponReady", "inRange", "lineOfSight", "isolatedCone"}
    ints = {"level", "weaponMin", "weaponMax", "npcHealth", "actorHealth", "damage", "sweep", "critical"}
    _check(set(row) == _ENVELOPE | flags | ints | {"npc","weapon","site664","learned","inStance","distance","mitigation"}
           and _ints(row, ints) and _numbers(row, ("distance", "mitigation"))
           and row["level"] == 24 and row["learned"] == ["fs_flurry_1", "fs_dm_1"]
           and all(row[k] is True for k in flags) and row["inStance"] is False
           and _id(row["npc"]) and _id(row["weapon"]) and len({row["actor"], row["npc"], row["weapon"]}) == 3
           and row["weaponMin"] == 145 and row["weaponMax"] == 300 and 2.5 <= row["distance"] <= 3.5
           and min(row["npcHealth"], row["actorHealth"]) > 0
           and (row["damage"], row["sweep"], row["critical"]) == ((2,2,1) if prior else (0,0,0)))
    site664(dict(verb="setup", status="setup", site664=row["site664"]))
    if prior:
        _check(all(row[k] == prior[k] for k in ("npc", "weapon", "mitigation", "actorHealth", "npcHealth", "site664")))


def _ready(plan, row, prior):
    recipe = plan["recipe"]
    if recipe == "medic727":
        _medic(row, prior)
    elif recipe == "jedi89":
        _jedi(row, prior)
    elif recipe == "palace77":
        spawn = plan["setup"]["spawn"]
        _check(set(row) == _ENVELOPE | set("x y z scene parent posture theme_park_jabba space_access_jabba".split())
               and _numbers(row, "xyz") and row["scene"] == "tatooine" and row["parent"] == "0"
               and type(row["posture"]) is int and row["posture"] == 0
               and row["theme_park_jabba"] is False and row["space_access_jabba"] is False
               and math.dist([row[k] for k in "xyz"], spawn["world_xyz"]) <= spawn["tolerance_m"])
    elif recipe == "scout1002":
        _check(set(row) == _ENVELOPE | set("item key level alignment pvp_type bag pending no_trade".split())
               and _ints(row, ("level","alignment","pvp_type")) and row["level"] == 90
               and row["alignment"] == -615855020 and row["pvp_type"] == 1
               and row["key"] == plan["setup"]["item"]["key"] and _id(row["item"]) and _id(row["bag"])
               and len({row["actor"], row["item"], row["bag"]}) == 3
               and row["pending"] is True and row["no_trade"] is True)
    else:
        raise ValueError(ERR)


class Exchange:
    """Single-actor, one-use request. A failed publication is never retried."""

    validate = staticmethod(_validate)

    def __init__(self, ticket, profile, birth, guard):
        self._plan = self.validate(ticket, profile, birth)
        self._inputs = (ticket, profile, birth)
        self._pin = fingerprint(self._inputs)
        self._ticket = dict(ticket)
        self._actor, self._guard = profile["characterId"], guard
        self._created, self._creation_sha = birth["created_ms"], birth["creation_receipt_sha"]
        self._root = Path(ticket["board"])
        self._lock = Lock()
        self._phase = "begin"
        self.hold = None
        self._serial = 0
        self._bonus_ready = False
        self._last = None
        self._bind = self._setup = self._prior = self._arm = None
        self._end = ticket["expires"] * 1000
        self.request_sha = self.setup_sha = self.cast_sha = self.bonus_sha = None

    def _current(self):
        _check(self._guard() is not False and fingerprint(self._inputs) == self._pin and _ms() < self._end)
        _check(os.environ.get("DOCKER_CONTEXT", _CONTEXT) == _CONTEXT and
               (not os.getenv("DOCKER_HOST") or os.environ["DOCKER_HOST"].startswith("unix:///")))
        where = volume220._descriptor(self._root)
        _check(where["generation"] == self._ticket["generation"])
        return where

    def _call(self, op, phase):
        _check(self._current() == self._target)
        data = [self._target, self._actor, op, self._bind, self._permit, self._proof, phase,
                self._prior, self._arm, self._serial, self._last]
        channel = volume220.subprocess
        remaining = self._read_limit - time.monotonic() if phase == "read" else 10
        _check(remaining > 0)
        out = channel.run(list(_COMMAND), input=_program(data), stdout=channel.PIPE,
                          stderr=channel.DEVNULL, timeout=remaining)
        _check(out.returncode == 0 and self._current() == self._target
               and (phase != "read" or time.monotonic() < self._read_limit))
        try:
            parsed = loads(out.stdout.decode("ascii"), max_bytes=32768)
            if self._ticket["recipe"]=="burst400" and phase!="setup" and op=="poll":
                _check(type(parsed) is list and len(parsed)==4)
                pins=parsed.pop()
                previous=self._last["pins"]
                _check(type(pins) is list and pins[:len(previous)]==previous and len(pins)<=24
                       and all(_hex(v) for v in pins))
                self._last["pins"]=pins
            _check(type(parsed) is list and len(parsed) == 3)
            bind, raw, consumed = parsed
            _check(type(consumed) is bool and (not consumed or op == "poll" and phase != "read"))
            _check(type(bind) is list and len(bind) == 4 and
                   all(type(i) is int and i >= 0 for i in bind) and bind[1] and bind[3]
                   and (op == "begin" or bind == self._bind)
                   and (raw is None or op in ("arm","poll") and type(raw) is str and raw.isascii()))
        except (UnicodeError, RecursionError, ValueError):
            raise ValueError(ERR) from None
        self._bind = bind
        return raw, consumed

    def arm(self):
        """Before World entry publish proof first and request last. Return only SHA."""
        with self._lock:
            _check(self._phase == "begin")
            self._phase = None
            self.hold = "setup-publication-unknown"
            self._target = deepcopy(self._current())
            t = self._ticket
            self._start = _ms()
            self._end = min(self._end, self._start + 180000)
            _check(0 <= self._start - self._created <= 120000 and self._start < self._end < 10**13)
            self._nonce = secrets.token_hex(16)
            _check(_hex(self._nonce, 32) and self._nonce != t["attempt"])
            prefix = "|".join(("A766", t["tester"], t["recipe"], self._actor, t["attempt"],
                               t["generation"], NATIVE, self._nonce, str(self._created),
                               str(self._start), str(self._end)))
            self._proof = "|".join((prefix, self._creation_sha, t["authorization_sha"]))
            self._permit = prefix + "|" + _sha(self._proof)
            self.request_sha = _sha(self._permit)
            self._call("begin", "setup")
            self._phase = "setup"
            self.hold = "setup-preflight-unknown"
            return self.request_sha

    def _await(self, phase, earliest, closed=None):
        until = time.monotonic() + (self._end - _ms()) / 1000
        if phase == "read":
            until = min(until, self._read_limit)
        raw, consumed = closed, False
        while raw is None:
            _check(time.monotonic() < until)
            raw, consumed = self._call("poll", phase)
            if raw is None:
                if consumed:
                    self.hold = phase + "-consumed-result-unknown"
                time.sleep(max(0, min(0.2, until - time.monotonic())))
        self.hold = phase + "-receipt-unverified"
        try:
            _check(raw.startswith("{") and raw.endswith("}") and "\r" not in raw and "\n" not in raw)
            r = loads(raw, max_bytes=16384)
            _check(type(r) is dict and _ENVELOPE <= set(r)
                   and r["actor"] == self._actor and r["nonce"] == self._nonce
                   and r["request_sha"] == self.request_sha and type(r["observed_ms"]) is int
                   and self._start <= r["observed_ms"] <= _ms() < self._end
                   and (phase == "setup" or self._setup["observed_ms"] <= r["observed_ms"])
                   and (phase != "setup" or consumed)
                   and (r["status"] == "hold" or closed is None and (consumed or phase == "read")
                        and earliest <= r["observed_ms"])
                   and all(r[k] == self._ticket[k] for k in ("recipe", "attempt", "generation")))
            if r["status"] == "hold":
                _check(set(r) == _ENVELOPE | {"reason"} and type(r["reason"]) is str
                       and re.fullmatch("[a-z0-9-]{1,48}", r["reason"]))
            elif phase == "read":
                _check(r["status"] == "ready" and set(r) == _ENVELOPE | set(
                    "index scene parent local world yaw posture theme_park_jabba space_access_jabba read_sha".split())
                    and type(r["index"]) is int and r["index"] == self._serial and r["read_sha"] == _sha(self._arm)
                    and r["scene"] == "tatooine" and (r["parent"] == "0" or _id(r["parent"]))
                    and all(type(r[k]) is list and len(r[k]) == 3 and _numbers(r[k],range(3))
                            for k in ("local","world"))
                    and _numbers(r,["yaw"]) and type(r["posture"]) is int
                    and type(r["theme_park_jabba"]) is bool and type(r["space_access_jabba"]) is bool)
            else:
                _check(r["status"] == "ready")
                _ready(self._plan, r, self._setup)
        except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
            raise ValueError(ERR) from None
        if r["status"] == "hold":
            known = r["reason"] in _REASONS or (
                self._ticket["recipe"] == "jedi89" and r["reason"] in _JEDI_HOLDS.get(phase, ()))
            reason = r["reason"] if known else "unknown"
            self.hold = phase + "-hold-" + reason
        else:
            self.hold = None
        if phase == "setup":
            self._prior, self._setup = raw, deepcopy(r)
            self.setup_sha = _sha(raw)
            if r["status"] == "ready":
                self._phase = {"medic727": "cast", "jedi89": "bonus", "palace77":"read"}.get(r["recipe"])
                if self._phase == "read":
                    self._end = min(self._ticket["expires"] * 1000, r["observed_ms"] + 900000)
        elif phase == "read":
            self._last = _sha(raw)
            if r["status"] == "ready":
                self._phase = "read"
        elif phase == "cast":
            self.cast_sha = _sha(raw)
        else:
            self.bonus_sha = _sha(raw)
            self._bonus_ready = r["status"] == "ready"
        return r

    def setup(self):
        """Read the matching setup response after entry. Hold is terminal."""
        with self._lock:
            _check(self._phase == "setup")
            self._phase = None
            return self._await("setup", self._start)

    def _follow(self, phase, suffix):
        self._arm = "|".join(("A766", self.request_sha, self._nonce, self.setup_sha)) + suffix
        earliest = _ms()
        self.hold = phase + "-publication-unknown"
        closed, _ = self._call("arm", phase)
        self.hold = phase + "-response-unknown"
        return self._await(phase, earliest, closed)

    def cast(self, arm):
        """Request only the Medic pool adjustment. The peer alone performs the cast."""
        with self._lock:
            _check(self._phase == "cast")
            self._phase = None
            fields = set("actor attempt scope generation command".split())
            numbers = set("life sequence health maxHealth action maxAction revision maxRevision".split())
            r = self._setup
            _check(type(arm) is dict and set(arm) == fields | numbers
                   and all(arm[k] == r[k] for k in ("actor", "attempt", "generation", "command"))
                   and arm["scope"] == self._ticket["authorization_sha"]
                   and _ints(arm, numbers) and all(0 <= arm[k] <= 0xffffffff for k in numbers)
                   and arm["life"] > 0 and 0x40000000 < arm["sequence"] < 0x80000000
                   and arm["health"] == arm["maxHealth"] == r["max_health"]
                   and arm["action"] == arm["maxAction"] == r["max_action"])
            return self._follow("cast", "")

    def bonus(self, base_sha):
        """Supervisor authenticates the landed base window and readiness via guard."""
        with self._lock:
            _check(self._phase == "bonus")
            self._phase = None
            _check(_hex(base_sha) and base_sha not in (self.request_sha, self.setup_sha, self._creation_sha,
                                                       self._ticket["authorization_sha"]))
            return self._follow("bonus", "|" + base_sha)


    def self(self, serial):
        """One ordered Palace self observation, including any contrary facts."""
        with self._lock:
            _check(self._phase == "read" and type(serial) is int and serial == self._serial + 1 <= 2048)
            self._phase = None
            self._serial = serial
            self._read_limit = time.monotonic() + 6
            return self._follow("read", "|" + str(serial))

    def end(self):
        """Stop the Palace reader only. No extra observation or player command."""
        with self._lock:
            _check(self._phase == "read" and self._serial)
            self._phase = None
            self._arm = self.setup_sha
            self._read_limit = time.monotonic() + 6
            self._call("end", "read")

    def binding(self):
        """Private J442 caller only, after confirmed setup on this generation."""
        with self._lock:
            _check(self._ticket["recipe"] == "jedi89" and self._setup and self._setup["status"] == "ready"
                   and (self._phase == "bonus" or self._bonus_ready) and self._current() == self._target)
            return dict(self._ticket), deepcopy(self._target)
