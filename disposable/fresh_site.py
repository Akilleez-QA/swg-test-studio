"""Check the terrain pair actually measured on the new actor."""
import math
import struct
from swg_test_studio.pull_board import fingerprint, require
SITE="Unexpected exterior Jedi location or height difference."

def _float32(value):
    require(type(value) in (float, int), SITE)
    try:
        result = struct.unpack("!f", struct.pack("!f", value))[0]
    except (ValueError, OverflowError, struct.error):
        raise ValueError(SITE) from None
    require(math.isfinite(result), SITE)
    return result


def site664(receipt, previous=None):
    """Check only W4's extra field after ordinary authenticated J501 decoding.

    Store the returned digest privately for the fixture and pass it on every
    later setup/current. No client choice of position or inference of clearance.
    """
    verb = receipt.get("verb")
    values = receipt.get("site664")
    require(verb in ("setup", "current") and receipt.get("status") == verb
            and (previous is not None or verb == "setup")
            and type(values) is list and len(values) == 6
            and all(type(k) is int for k in values[:3]), SITE)
    index, x, z = values[:3]
    offsets = [(0, 0)] + [(dx*r, dz*r) for r in (2, 4, 8, 16)
        for dx, dz in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1))]
    require(0 <= index < len(offsets) and (x+4883, z+5028) == offsets[index], SITE)
    actor, npc, difference = map(_float32, values[3:])
    require(actor != 0 and npc != 0 and difference == abs(_float32(actor-npc))
            and difference < _float32(0.4), SITE)
    stamp = fingerprint(values)
    require(previous is None or previous == stamp, SITE)
    return stamp
