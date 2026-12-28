"""In-memory C838 examples only. No file, actor, clock, credential or transport."""
from copy import deepcopy
from hashlib import sha256
from math import ceil, hypot
from unittest import TestCase

import legs838 as legs


def digest(value):
    return sha256(value.encode("ascii")).hexdigest()


def approach(start, imperial):
    path = []
    for end in (([-288, 2, -6940] if imperial else [-276, 2, -6930]), [-301, 2, -6940]):
        count = ceil(hypot(start[0]-end[0], start[2]-end[2])/1.5)
        for n in range(1, count+1):
            path.append([a+(b-a)*n/count for a, b in zip(start, end)])
        start = end
    return path


def start(imperial=True, offset=0):
    point = [-282+offset, 2, -6940 if imperial else -6930]
    prefix = "quest/legacy_button_" + ("" if imperial else "reb_")
    return dict(status="ready", recipe="cache68imperial" if imperial else "cache68rebel",
                actor="20", attempt="a"*32, generation="f"*64, nonce="b"*32, request_sha=digest("request"),
                observed_ms=1900000000010, x=point[0], y=point[1], z=point[2], cell="0", posture=0,
                speaker="22", cleared=True, world_xyz=point, approach=approach(point, imperial),
                journal=dict(completed=prefix+"valarian", normal_grant=prefix+"darklighter",
                             grant_count=1, other_cache_absent=True, terminal_credit=False))


def wire(prior):
    cave = prior["kind"] == "entry"
    leg, active, done = ("cave", "1f08", "0007") if cave else ("return", "1e08", "0107")
    pending = dict(kind="terminal" if cave else "return", recipe=prior["recipe"],
                   previous=prior["receipt"], revision=11 if cave else 12,
                   active_mask=int(active, 16), done_mask=int(done, 16))
    peer = digest(leg+"peer")
    raw = "|".join(["C838", prior["request_sha"], prior["nonce"], leg, prior["receipt"],
                    active, done, peer])
    world = [101, 3, 55] if cave else [-301, 2, -6940]
    x, y, z = [46.5428, -81.0157, -236.401] if cave else world
    row = dict(status="ready", actor="20", recipe=prior["recipe"], attempt="a"*32, nonce="b"*32,
               generation="f"*64, observed_ms=prior["observed_ms"]+250, request_sha=digest("request"),
               x=x, y=y, z=z, world_xyz=world, cell="99" if cave else "0", cleared=True, posture=0,
               leg=leg, arm_sha=digest(raw), parent_sha=prior["receipt"], peer_sha=peer,
               active_mask=active, done_mask=done, target="21" if cave else "22",
               distance=2.0 if cave else 3.0, line_of_sight=True)
    return pending, peer, raw, row


def current(p):
    return dict(actor="20", ordinary=True, combat=False, posture=0, parent=p["parent"], scene="tatooine",
                world=p["world"].copy(), local=p["local"].copy(), revision=p.get("revision", 5),
                cell=11 if p["parent"] == "99" else 0,
                terminal=dict(id="21", parent="99", cell=11, building="98",
                              template="object/tangible/quest/legacy_darklighter_pallet1_datapad.iff",
                              building_template="object/building/tatooine/cave_tatooine_legacy_darklighter.iff",
                              local=[44.5428, -81.0157, -236.401]),
                draci=dict(id="22", combat=False, in_range=True, world=[-304, 2, -6940]))


class Legs(TestCase):
    def test_literal_both_branches_and_two_legs(self):
        for imperial in (True, False):
            row = start(imperial)
            setup = legs.setup(row, digest("setup"))
            self.assertEqual(setup["arrival_count"], 4)
            self.assertEqual(setup["approach"][3], [-288, 2, -6940] if imperial else [-276, 2, -6930])
            initial = legs.project(setup, current(setup))
            self.assertEqual(initial["revision"], 5)
            self.assertNotIn("approach", initial)
            prior = setup
            for leg in ("cave", "return"):
                pending, peer, raw, reply = wire(prior)
                self.assertEqual(legs.arm(prior, pending, peer), raw)
                self.assertEqual(len(raw.split("|")), 8)
                p = legs.landing(reply, digest(leg), prior, pending, peer)
                out = legs.project(p, current(p))
                self.assertEqual(out["kind"], "terminal" if leg == "cave" else "return")
                self.assertEqual(out["receipt"], digest(leg))
                self.assertEqual(out["previous"], prior["receipt"])
                self.assertEqual(out["parent"], reply["cell"])
                self.assertEqual(out["revision"], pending["revision"])
                self.assertEqual(out["world"], reply["world_xyz"])
                self.assertEqual(out["local"], [reply[k] for k in "xyz"])
                if leg == "cave":
                    self.assertEqual((out["cell"], out["building"]), (11, "98"))
                    self.assertNotEqual(out["local"], out["world"])
                prior = p
            self.assertRaises(ValueError, legs.arm, prior, pending, peer)

    def test_measured_start_and_path_only(self):
        self.assertEqual(legs.setup(start(offset=.01), digest("setup"))["arrival_count"], 5)
        for change in (lambda r: r["approach"].pop(0), lambda r: r["approach"].reverse(),
                       lambda r: r["approach"][1].__setitem__(1, 99),
                       lambda r: r["approach"].insert(0, r["world_xyz"]),
                       lambda r: r["approach"][-1].__setitem__(0, True),
                       lambda r: r.pop("world_xyz"), lambda r: r.update(y=float("nan")),
                       lambda r: r.update(cell="99"), lambda r: r.update(cleared=1),
                       lambda r: r.update(posture=False), lambda r: r.update(status="hold"),
                       lambda r: r.update(x=-288), lambda r: r.update(extra=True)):
            row = start()
            change(row)
            self.assertRaises(ValueError, legs.setup, row, digest("setup"))

    def test_exact_journal(self):
        for wrong in (dict(completed="quest/legacy_button_valarian_v2"),
                      dict(normal_grant="quest/legacy_button_reb_darklighter"),
                      dict(grant_count=True), dict(grant_count=2), dict(terminal_credit=0),
                      dict(terminal_credit=True), dict(other_cache_absent=1),
                      dict(other_cache_absent=False), dict(reward=False)):
            row = start()
            row["journal"].update(wrong)
            self.assertRaises(ValueError, legs.setup, row, digest("setup"))

    def test_mask_channel_and_predecessor_substitution(self):
        prior = legs.setup(start(), digest("setup"))
        for leg in ("cave", "return"):
            pending, peer, raw, row = wire(prior)
            for wrong in (dict(kind="cave"), dict(previous="0"*64), dict(active_mask=True),
                          dict(done_mask=0), dict(recipe="cache68rebel"), dict(revision=None),
                          dict(x=5)):
                self.assertRaises(ValueError, legs.arm, prior, {**pending, **wrong}, peer)
            for wrong in (dict(status="hold"), dict(leg="other"), dict(arm_sha=digest(raw+"\n")),
                          dict(parent_sha=peer), dict(peer_sha="0"*64), dict(active_mask="1F08"),
                          dict(done_mask="7"), dict(actor="21"), dict(nonce="f"*32),
                          dict(request_sha=digest("unrelated")), dict(generation=digest("old")),
                          dict(target="0"), dict(target="20"), dict(distance=5), dict(distance=0),
                          dict(distance=True), dict(line_of_sight=None), dict(cleared=False),
                          dict(cell="0" if leg == "cave" else "99"), dict(cell="-130"),
                          dict(observed_ms=prior["observed_ms"])):
                self.assertRaises(ValueError, legs.landing, {**row, **wrong}, digest(leg), prior, pending, peer)
            self.assertRaises(ValueError, legs.landing, row, prior["receipt"], prior, pending, peer)
            if leg == "return":
                self.assertRaises(ValueError, legs.arm, prior, pending, prior["peer_sha"])
                self.assertRaises(ValueError, legs.arm, prior, dict(pending, revision=11), peer)
            prior = legs.landing(row, digest(leg), prior, pending, peer)

    def test_separate_current_corroboration(self):
        prior = legs.setup(start(), digest("setup"))
        for leg in ("cave", "return"):
            pending, peer, _, row = wire(prior)
            p = legs.landing(row, digest(leg), prior, pending, peer)
            c = current(p)
            for change in (dict(world=[0, 0, 0]), dict(revision=0), dict(ordinary=None), dict(combat=True),
                           dict(actor="99"), dict(scene="endor"), dict(posture=8)):
                self.assertRaises(ValueError, legs.project, p, dict(c, **change))
            field = "terminal" if leg == "cave" else "draci"
            for change in ([dict(cell=-130), dict(template="other"), dict(building="99"),
                            dict(parent="0"), dict(local=[1, 2, 3])] if leg == "cave"
                           else [dict(id="21"), dict(world=[-302, 2, -6940]), dict(combat=None)]):
                altered = deepcopy(c)
                altered[field].update(change)
                self.assertRaises(ValueError, legs.project, p, altered)
            prior = p
