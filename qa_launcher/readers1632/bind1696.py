"""Dormant 904 dispatch. In-memory source composition only, no grant parameter."""
from hashlib import sha256

INPUT = "f19894ffb5bc031f72b101c8d5b838275a02b6055b21d616107a1e21def86085"
CALLER = "aef6268cf76f7126b5c97f0951599db370614607eec74ffbac81a0fd8dd4ec4f"
DELTA = "d2ab15f057a5a50544f5339fda7114c4ace4ad734255dff5aa7e546cf5436282"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def once(data, anchor, new):
    require(data.count(anchor) == 1, "missing or ambiguous source anchor")
    return data.replace(anchor, new, 1)


def compose(source, caller, conditional):
    """Return joined bytes. W4 owns the exact enclosing source and inverse."""
    prefix, end, rest = source.partition(b"    // C998. A second drop")
    require(end and sha256(source).hexdigest() == INPUT, "dispatch preimage")
    require(sha256(caller).hexdigest() == CALLER and
            sha256(conditional).hexdigest() == DELTA, "conditional preimage")
    require(source.count(b"hunt903BeforeRoll(") == 1 and
            source.count(b'"hunt904"') == 1 and b"prior1468(" not in source and
            b'run.putIfAbsent("hunt903.used"' in rest, "pre-roll bridge")
    # Take the conditional's admission and dispatch lines, never its old allowlists.
    added = [line[1:] for line in conditional.splitlines(True) if line.startswith(b"+")]
    role, = [line for line in added if b'"904-role"' in line]
    dispatch, = [line for line in added if b'case "hunt904"' in line]
    require(caller in b"".join(added), "conditional caller mismatch")
    prefix = once(prefix, b'p[2].matches("give1198|', b'p[2].matches("hunt904|give1198|')
    scope = b'        e1162Scope(p);'
    prefix = once(prefix, scope, role + scope)
    start = b'if("start".equals(phase) && ("give1198".equals(p[2])'
    prefix = once(prefix, start, start.replace(b'("give1198"', b'("hunt904".equals(p[2]) || "give1198"'))
    case = b'                    case "fishing617":f1461Out(self,r,phase);break;\n'
    prefix = once(prefix, case, case + dispatch)
    # Recheck the actor's actual location and process on both sides of the read.
    guard = b'        java.nio.file.Path dir=a766Dir(p[3]);'
    caller = once(caller, guard, b'''        location at=getLocation(s);
        jedi501Require(at!=null && "tatooine".equals(at.area) && !isIdValid(at.cell)
            && jedi501Local(s) && s.equals(getSelf()) && !run.containsKey("hunt903.used")
            && pvpGetAlignedFaction(s)==0 && pvpGetType(s)==PVPTYPE_NEUTRAL
            && getLevel(s)>=1 && getLevel(s)<24 && isIdValid(utils.getInventoryContainer(s)),"904-local");
''' + guard)
    consume = b'        a766Once(p[3],"step0.used",text);'
    caller = once(caller, consume, b'''        jedi501Require("6b9e428048e96c5f3f14142511e3e3ec9675f6f410c9966851a032f19846beb5".equals(f[6])
            && java.nio.file.Files.notExists(dir.resolve("setup.json"),jedi501No)
            && java.nio.file.Files.notExists(dir.resolve("step0.used"),jedi501No),"904-preimage");
''' + consume)
    emit = b'        a766Ready(s,run,fields+'
    caller = once(caller, emit, b'''        location after=getLocation(s);
        jedi501Require(after!=null && "tatooine".equals(after.area) && !isIdValid(after.cell)
            && "tatooine".equals(getCurrentSceneName()) && s.equals(getSelf()) && jedi501Local(s)
            && java.util.Arrays.equals(p,a766Bound(s,run)),"904-authority");
''' + emit)
    require(caller.count(b'"BIND_904"') == role.count(b'"BIND_904"') == 1, "admission gate")
    return prefix + end + rest + b"\n" + caller
