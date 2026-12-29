"""Rotate authentication separately from historical membership and authorization."""
from .pull_board import fingerprint, require, hex_digest
FIELD="owner_recovery1233"
ROLES=("W1","W2","W3","W8")


def effective(state):
    current={r:m["fingerprint"] for r,m in state["members"].items()}
    current["W1"]=state["manager"]
    if state["format"]==1:
        require(FIELD not in state,"Missing recovery version")
        return current
    require(state["format"]==2 and state.get(FIELD),"Unknown authority format")
    seen=set(current.values())
    for link in state[FIELD]:
        roles=link["roles"]
        require(roles and roles[0]=="W1" and len(roles)==len(set(roles)) and set(roles)<=set(ROLES)
                and link["root"]==state["root"] and link["inode"]==state["inode"]
                and link["prior"]=={r:current[r] for r in roles}
                and set(roles)==set(link["current"]),"Invalid owner continuity")
        for r in roles:
            if r!="W1":
                require(link["prior_member"][r]==fingerprint(state["members"][r]),"Changed registered member")
            value=hex_digest(link["current"][r])
            require(value not in seen,"Reused workflow")
            seen.add(value)
            current[r]=value
    return current
