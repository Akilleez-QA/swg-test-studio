"""Ordinary command CRCs and a single measured observation window."""
from jedi_hits442 import join

STATUS = set("eligible ordinary learned scene bound actor_live npc_live weapon_direct attackable unexpired stopped".split())
FLAGS = set("legalNpc weaponReady inRange lineOfSight isolatedCone inStance".split())
BUFF = "fs_saber_reflect_buff"
# Same specific learned actions as jedi442.mjs. No family/rank substitution.
CRC = {BUFF: 0xc7f26116}
for base, values in (
    ("fs_flurry", (0xd5928d94, 0xd8d1ab4d, 0xdc10b6fa, 0xc257e6ff, 0xc696fb48, 0xcbd5dd91, 0xcf14c026)),
    ("fs_dm", (0xa7a4dd48, 0xaae7fb91, 0xae26e626, 0xb061b623, 0xb4a0ab94, 0xb9e38d4d, 0xbd2290fa)),
    ("fs_dm_cc_crit", (0x49f66877, 0x44b54eae, 0x40745319, 0x5e33031c, 0x5af21eab)),
):
    CRC.update({f"{base}_{rank}": code for rank, code in enumerate(values, 1)})


def _need(ok):
    if not ok:
        raise ValueError("Incomplete Jedi observation")


def _reply(gate, flags):
    _need(type(flags) is dict and set(flags) == FLAGS and
          all(v is None or type(v) is bool for v in flags.values()) and
          flags["legalNpc"] is flags["weaponReady"] is True and
          flags["inRange"] is not False and flags["lineOfSight"] is not False and
          (not gate["action"].startswith("fs_dm_cc_crit_") or flags["isolatedCone"] is True) and
          (gate["action"] != BUFF or flags["inStance"] is True))
    return dict(gate, **flags)


def _snapshot(step, gate, previous):
    """Concatenate pages from a single snapshot, never add successive snapshots."""
    rows, header = [], None
    while True:
        page = step("observe", **({"offset": len(rows)} if rows else {}))
        more = page.pop("more") if "more" in page else False
        part = page.pop("displays")
        _need(type(more) is bool and type(part) is list and len(part) <= 8 and
              (not more or len(part) == 8) and (not rows or part) and
              len(rows)+len(part) <= 64 and (not more or len(rows)+len(part) < 64))
        if header is None:
            header = page
            _need(set(header) == set(gate) | {"sent","ack","fault"} and header["sent"] is True and
                  all(type(header[k]) is type(v) and header[k] == v for k,v in gate.items()))
        else:
            _need(header == page)
        rows.extend(part)
        if not more:
            break
    snapshot = dict(header, displays=rows)
    join(snapshot)  # Check actor, command sequence, weapon and both participants.
    if previous:
        _need(rows[:len(previous["displays"])] == previous["displays"] and
              (previous["ack"] is None or snapshot["ack"] == previous["ack"]))
    return snapshot
