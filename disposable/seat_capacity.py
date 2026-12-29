"""Concurrent capacity over authenticated records, in chronological order.

Supply all historical sessions with immutable identity keys, including the
creation receipt. The caller verifies provenance and retains the original
records. A projection grants no permission and must be recomputed in the
admission transaction. Active and reserved seats may overlap.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Session:
    seat: str
    identities: tuple
    retired: bool
    entered: bool
    logout_confirmed: bool
    process_ended: bool

    @property
    def released(self):
        return all(v is True for v in (self.retired, self.entered,
                                      self.logout_confirmed, self.process_ended))


def inventory(seats, history, *, active=(), reserved=(), occupied=(), unnamed=0):
    seats = tuple(seats)
    pool = set(seats)
    if (not pool or len(pool) != len(seats) or type(unnamed) is not int
            or unnamed < 0 or any(type(s) is not str or not s for s in seats)):
        raise ValueError("Invalid capacity")
    spent, unresolved = set(), set()
    births = width = 0
    for row in history:
        keys = row.identities
        if (row.seat not in pool or row.seat in unresolved or not keys
                or (births and len(keys) != width)
                or any(type(k) is not str or not k.strip() for k in keys)):
            raise ValueError("Invalid session")
        width = len(keys)
        names = set(enumerate(k.casefold() for k in keys))
        if spent.intersection(names):
            raise ValueError("Repeated identity")
        spent.update(names)
        births += 1
        if not row.released:
            unresolved.add(row.seat)
    groups = dict(active=set(active), reserved=set(reserved),
                  occupied=set(occupied), unresolved=unresolved)
    blocked = set().union(*groups.values())
    if not blocked <= pool:
        raise ValueError("Unknown seat")
    charged = len(groups["active"] | unresolved) + unnamed
    if charged > len(pool):
        raise ValueError("Capacity exceeded")
    free = tuple(s for s in seats if s not in blocked)
    return dict(active=len(groups["active"]) + unnamed, charged=charged,
                protected={s: tuple(k for k, v in groups.items() if s in v)
                           for s in seats if s in blocked},
                births=births, free=free, remaining=min(len(free), len(pool)-charged))
