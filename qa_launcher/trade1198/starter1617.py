"""Check both original signed role tickets before the first ordinary creation."""
from time import time

CASE = "Controller-P15-1198"
ROLES = {"actor":"give1198", "partner":"receive1198"}

def tickets(first, ticket_for, envelope, *, generation, build):
    pair = {}
    for role, recipe in ROLES.items():
        t = first if role == "actor" else ticket_for(role)
        envelope(t, role=True)
        if (t != dict(first, id=CASE, tester="W8", generation=generation, build=build,
                      recipe=recipe, role=role, slot=t["slot"], profession=None)
                or t["expires"] <= time() or t["slot"] in {x["slot"] for x in pair.values()}):
            raise ValueError("gift-role-binding")
        pair[role] = dict(t)
    return pair
