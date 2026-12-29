"""One in-session read of the authenticated bandolier issuance. No item action."""
import json
from pathlib import Path
import re
import time

from . import driver_claim, fixture738, gameplay, parity
from .model import exact
from .pull_board import fingerprint, require, sha


def spool_pin(directory, attempt):
    path = Path(directory).absolute()
    parity.private(path, directory=True)
    require(path.resolve() == path, "Private observation directory required")
    return fingerprint([attempt, str(path), path.stat().st_dev, path.stat().st_ino])


def validate_queue(data, slots, settings):
    require(len(slots) == 1 and slots[0] in parity.SLOTS and data["runs"] == [
        dict(id="view738", suite="view738", bindings={"fresh":slots[0]}, resources=["bandolier738"])],
        "Use one original slot, one exact bandolier observation")
    exact(settings, ("anchor", "templates"), "reviewed client observations")
    anchor, templates = settings["anchor"], settings["templates"]
    exact(anchor, ("key", "value"), "positive Examine anchor")
    require(isinstance(anchor["key"], str) and re.fullmatch("[A-Za-z0-9_.:@-]{1,96}", anchor["key"])
            and "no_trade" not in anchor["key"].lower()
            and isinstance(anchor["value"], str) and 0 < len(anchor["value"]) <= 160
            and anchor["value"].isprintable(), "Pin a positive attribute independent of the trade checks")
    require(isinstance(templates, dict) and len(templates) <= 3 and all(
        re.fullmatch("[1-9][0-9]{0,9}", key) and int(key) < 2**32 and isinstance(value, str)
        and (value in (gameplay.ITEMS[gameplay.BANDOLIER][fixture738.ITEM],
                       "object/tangible/inventory/shared_character_inventory.iff")
             or re.fullmatch(r"object/creature/player/[a-z0-9_-]+\.iff", value))
        for key, value in templates.items()), "Only verified actor, inventory and bandolier templates")


def update(job, data, now):
    """Supervisor-only receipt. A measurement never creates a service permit."""
    require("fixture738" in job["plan"], "No one-item scope")
    ctx = job["temporary738"]
    operation = data["owner"]["operation"]
    require(ctx["expiry"] > now*1000 and ctx.get("watch") and ctx["watch"] == data.get("watch"),
            "Absent or stale baseline")
    if data["phase"] == "watch":
        require(ctx["next"] == "issue" and "watching" not in ctx, "Already admitted")
        ctx["watching"] = operation
        return dict(watching=operation)
    require(data["phase"] == "measured" and ctx.get("watching") == operation and
            ctx["next"] == "checked" and ctx.get("view") and ctx["view"] == data["before"]
            and ctx["tag"] == data["tag"] and "measurement" not in ctx, "Stale or repeated result")
    result = parity.outcome(data)
    stable = data["stable"] is True
    conclusive = (stable and result["menu"] in ("absent","disabled","enabled")
                  and result["examine"] in ("match","mismatch"))
    passed = conclusive and result["passed"] and result["menu"] == "absent" and result["examine"] == "match"
    verdict = "pass" if passed else "fail" if conclusive else "inconclusive"
    evidence = dict(attempt=job["attempt"], generation=job["realm"]["generation"],
                    bindings=job["bindings"], operation=operation, item_tag=ctx["tag"],
                    watch=ctx["watch"], before=ctx["view"], outcome=verdict, stable=stable,
                    menu157=result["menu"], attributes=result["examine"], observed=now)
    ctx["measurement"] = evidence
    return dict(measurement=fingerprint(evidence), evidence=evidence)


class Observer(parity.Team):
    single_session = True

    def __init__(self, job, window, directory, owner, grant, profiles):
        self.owner, self.directory = owner, directory
        self.attempt = grant["attempt"]
        self.profile = profiles[owner["pool"][0]]
        self.generation = grant["generation"]
        self.restored = False
        context = parity.check_grant(owner)["observer"]
        scope, attempt, generation, expiry = context["prefix"].split()
        require(attempt == self.attempt and generation == self.generation and
                re.fullmatch("[a-f0-9]{32}", scope) and int(expiry) == context["expiry"]
                and context["next"] == "issue" and not context.get("watch")
                and context["spool"] == spool_pin(directory, attempt),
                "Not this fresh enrollment and generation")
        self.folder = directory / ("studio738-" + scope)
        self.prefix = context["prefix"]
        self.baseline = None
        self.target = None
        self.clock = None
        settings = job["observation"]
        task = dict(kind="view738", attempt=attempt, generation=generation,
                    template=gameplay.ITEMS[gameplay.BANDOLIER][fixture738.ITEM],
                    menu=gameplay.CONTROL["fresh"], templates=settings["templates"],
                    checks=gameplay.fixture_template_for_role("fresh") + [settings["anchor"]])
        window.expires = min(window.expires, int(expiry)//1000)
        super().__init__({"fresh":task}, window)
        self.check_files(context)
        require(fixture738.read_private(self.folder / "arm.permit") == self.prefix
                and not any((self.folder / f).exists() for f in ("arm.used","ready.receipt","issue.permit")),
                "Arm already consumed, missing or changed")

    def check_files(self, context):
        parity.private(self.folder, directory=True)
        require(self.folder.resolve() == self.folder and not (self.folder/"hold").exists()
                and context["prefix"] == self.prefix
                and context["spool"] == spool_pin(self.directory, self.attempt)
                and fixture738.private_profile(self.directory, self.owner["pool"][0]) == self.profile,
                "Changed private profile or held operation")

    def current(self):
        self.window.guard()
        context = parity.check_grant(self.owner)["observer"]
        self.check_files(context)
        return context

    def await_state(self, key, peer):
        while True:
            context = self.current()
            require(peer.quiet(), "Lost the original peer")
            if context.get(key):
                return context
            time.sleep(.35)

    def checked_identity(self, context, count):
        session, item, _ = fixture738.validate_chain(
            self.folder, context, self.profile["characterId"], count, int(time.time()*1000))
        ready = fixture738.read_private(self.folder/"ready.receipt")
        require(sha(ready.encode()) == context["watch"], "Changed ready record")
        bag = ready[len(self.prefix)+1:].split(" ")[3]
        if count == 1:
            self.baseline = (session, bag, context["watch"])
        require(self.baseline == (session, bag, context["watch"]), "Different server session")
        if count == 3:
            require(context["next"] == "checked" and context["watching"] == self.owner["operation"]
                    and context["view"] == context["records"]["before"]
                    and sha((self.attempt+":"+item).encode()) == context["tag"]
                    and (self.target is None or self.target == item), "Unverified scoped item")
        return bag, item

    def bind(self, peer, context, stage):
        bag, item = self.checked_identity(context, 1 if stage == "watch" else 3)
        payload = dict(stage=stage, attempt=self.attempt, generation=self.generation,
                       watch=context["watch"], bag=bag)
        if stage == "bind":
            driver_claim.extend_item(parity.LEASE, self.owner, self.attempt, item, bag)
            self.target = item
            payload.update(item=item, tag=context["tag"], before=context["view"])
        self.window.guard()
        peer.send("step " + json.dumps(payload))
        return peer.receive("step", 5).get("accepted") is True

    def measure(self, peer):
        failed = dict(passed=False, menu="unavailable", examine="unavailable")
        until = time.monotonic()+6
        while True:
            self.window.guard()
            peer.send("available")
            if peer.receive("available", 4).get("ready") is True:
                break
            if time.monotonic() >= until:
                return failed
            time.sleep(.2)
        self.checked_identity(self.current(), 3)
        self.issue(peer)
        answer = peer.receive(("examine_gate", "interaction"), 8)
        if answer["event"] == "examine_gate":
            self.checked_identity(self.current(), 3)
            peer.send("examine738")
            answer = peer.receive("interaction", 9)
        return parity.outcome(answer)

    def interact(self, peer):
        # Use the same two measured clock replies as a single-slot admission
        # before issue. This connection never mints a reusable admission.
        self.window.observe(peer)
        ctx = self.await_state("watch", peer)
        require(self.bind(peer, ctx, "watch"), "Missing original live actor or inventory")
        parity.board_call("node-738", dict(owner=self.owner, phase="watch", watch=ctx["watch"]))
        peer.record("watching738", watch=ctx["watch"])
        ctx = self.await_state("view", peer)
        _, start = peer.sample(2)
        if self.bind(peer, ctx, "bind"):
            result = self.measure(peer)
        else:
            result = dict(passed=False, menu="invalid", examine="invalid")
        end, _ = peer.sample(3)
        peer.send("verify")
        stable = peer.receive("verified", 5).get("stable") is True
        self.checked_identity(self.current(), 3)
        receipt = parity.board_call("node-738", dict(owner=self.owner, phase="measured",
            watch=ctx["watch"], tag=ctx["tag"], before=ctx["view"], stable=stable, **result))
        peer.record("measured738", **receipt)
        # The operator, independently, must check, remove and verify. No
        # automatic acceptance, deletion or disconnect on client mismatch.
        final = self.await_state("chain", peer)
        require(final["next"] == "complete" and final["measurement"] == receipt["evidence"],
                "Incomplete fixture procedure")
        session, item, _ = fixture738.validate_chain(
            self.folder, final, self.profile["characterId"], 6, int(time.time()*1000))
        require(session == self.baseline[0] and item == self.target and
                fingerprint(final["records"]) == final["chain"], "Different removal chain")
        self.restored = True
        return dict(start_ns=start, end_ns=end, passed=final["outcome"]=="pass", **receipt)
