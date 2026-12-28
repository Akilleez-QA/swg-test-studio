"""One signed E825 attempt through roster confirmation only.

The caller owns global slot reservations, ticket authentication and the Cache
sequence. Each branch has a separate attempt and new private folder. No actor
is selected here. Only record() receives the in-place private profile.
"""
import os
from pathlib import Path

import burst825
import cache825
import fresh_create as birth
from swg_test_studio import parity
from swg_test_studio.pull_board import fingerprint, require

ERR = "Expected a current, exact E825 role assignment."
_ROUTES = {"cache68imperial": "Imperial", "cache68rebel": "Rebel"}


def _tickets(ticket_for):
    first = ticket_for("actor")
    birth._envelope(first, role=True)
    first = first.copy()
    case = first["id"]
    if case == "Controller-P09-400":
        plan = burst825.requirements(case, {})
        roles = plan["setup"]["roles"]
    else:
        require(case == "Controller-P09-68" and first["recipe"] in _ROUTES, ERR)
        plan = cache825.requirements(case, {}, route=_ROUTES[first["recipe"]])
        roles = {"actor": plan["setup"]}
    require(first["tester"] == plan["tester"] and first["recipe"] == plan["recipe"], ERR)
    tickets = {}
    for role, setup in roles.items():
        t = first if role == "actor" else ticket_for(role)
        birth._envelope(t, role=True)
        require(t == dict(first, role=role, profession=setup["profession"], slot=t["slot"]), ERR)
        tickets[role] = t.copy()
    require(len({t["slot"] for t in tickets.values()}) == plan["actors"], ERR)
    return tickets


def provision(private_dir, library, ticket_for, record):
    """ticket_for(role) rechecks the signed job. record(role, receipt, profile)
    commits one confirmed receipt before proceeding. Either must raise on drift.
    """
    require(callable(ticket_for) and callable(record), ERR)
    tickets = _tickets(ticket_for)
    directory = Path(private_dir).absolute()
    require(directory.resolve(strict=True) == directory, ERR)
    parity.private(directory, directory=True)
    fd = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    births = {}
    def stop(status, reason, role):
        return dict(status=status, reason=reason, role=role, births=births)
    try:
        anchor = os.fstat(fd)
        def verify():
            require(os.path.samestat(anchor, parity.private(directory, directory=True).lstat()), ERR)
        verify()
        # One exclusive lock for this whole attempt. Retain it even on an
        # interrupted or partial birth. Never open a preexisting identity.
        try:
            birth._exclusive(fd, "birth825.once",
                             {role: fingerprint(t) for role, t in tickets.items()})
        except FileExistsError:
            return stop("blocked", "slot-exists", "actor")
        for role, t in tickets.items():
            for suffix in (".create", ".create.result", ".json"):
                try:
                    os.stat(t["slot"] + suffix, dir_fd=fd, follow_symlinks=False)
                except FileNotFoundError:
                    continue
                return stop("blocked", "slot-exists", role)
        for role, t in tickets.items():
            try:
                verify()
                current = ticket_for(role)
                birth._envelope(current, role=True)
                require(current == t, ERR)
            except (ValueError, KeyError, OSError, TypeError):
                return stop("blocked", "assignment", role)
            try:
                result = birth._create(t, directory, library, anchor=anchor, seen=births.values())
            except (OSError, ValueError):
                return stop("uncertain", "storage", role)
            births[role] = result
            if result["status"] != "created":
                return stop(result["status"], result["reason"], role)
            step = "folder"
            try:
                verify()
                step = "profile"
                p = parity.profile_set(directory, [t["slot"]])[t["slot"]]
                step = "commitment"
                require(result["profile"] == fingerprint(p), ERR)
                step = "folder"
                verify()
                step = "signed-commit"
                require(record(role, result.copy(), p) is not False, ERR)
            except (ValueError, KeyError, OSError, TypeError):
                return dict(stop("uncertain", "record", role), record_stage=step)
        return dict(status="created", births=births)
    finally:
        os.close(fd)
