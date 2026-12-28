"""Independent synthetic examples. No client, raw receipts or live state."""
from copy import deepcopy
import unittest

from swg_test_studio.action_guard import observed, restored


CASES = ("capture", "gift", "exchange", "cancel_pre_accept", "equip", "occupied_preflight", "duel", "strike", "escape")


def fixture(case):
    """Return (receipt, expected) with independently allocated dictionaries."""
    if case in ("gift", "exchange", "cancel_pre_accept"):
        kind = "trade"
        a = dict(actor="1", inventory="11", item="21", parent="11", arrangement=-1, open=False)
        b = dict(actor="2", inventory="12", item="22", parent="12", arrangement=-1, open=False)
        baseline = dict(first=a, second=b)
        if case in ("exchange", "gift"):
            if case == "gift":
                b["item"] = None
            state = dict(first=dict(a, item=b["item"]), second=dict(b, item="21"))
            action = dict(state=state, completions=["2", "1"], money_events=0)
        else:
            events = [
                dict(kind="begin", actor="1", partner="2"), dict(kind="begin", actor="2", partner="1"),
                dict(kind="offer", actor="2", item="21"), dict(kind="offer", actor="1", item="22"),
                dict(kind="cancel", actor="1"), dict(kind="sent_abort", actor="1"),
                dict(kind="abort", actor="2"), dict(kind="abort", actor="1"),
            ]
            action = dict(events=events, accepts=0, verifies=0, completions=0, money_events=0, transfers=0)
    elif case in ("equip", "occupied_preflight"):
        kind = "equip"
        row = dict(actor="1", inventory="11", item="21", parent="11", arrangement=-1, hold_r=[])
        baseline = dict(wearer=row)
        if case == "equip":
            action = dict(state=dict(wearer=dict(row, parent="1", arrangement=4, hold_r=["21"])), commands=1)
        else:
            row["hold_r"] = ["23"]
            action = dict(state=deepcopy(baseline), reason="occupied_hold_r", commands=0)
    elif case in ("duel", "strike"):
        kind = "combat"
        a = dict(actor="1", hp=90, combat=False, duels=[], queued=0, effects=0, auto=False)
        b = dict(a, actor="2", hp=100)
        baseline = dict(attacker=a, target=b)
        state = dict(attacker=dict(a, duels=["2"]), target=dict(b, duels=["1"]))
        action = dict(state=state, attacks=0, hits=0, damage=0)
        if case == "strike":
            action.update(attacks=1, hits=1, damage=7, source="1", defender="2")
            state["attacker"]["combat"] = True
            state["target"].update(combat=True, hp=93)
    elif case in ("capture", "escape"):
        kind = "graphical"
        baseline = dict(viewer=dict(actor="1", surface="a"*64, input="b"*64, panel="c"*64,
                                    keys_down=0, buttons_down=0, pending=0))
        if case == "capture":
            action = dict(actor="1", surface="a"*64, input="b"*64, panel="c"*64, inputs=0,
                          comparison=dict(verdict="match", changed=0, pixels=100))
        else:
            action = dict(actor="1", surface="a"*64, panel="c"*64, down=1, up=1,
                          before="approved_overlay", after="approved_baseline", changed=15)
    else:
        raise ValueError("unknown synthetic case")
    outcome = {"cancel_pre_accept": "cancelled", "occupied_preflight": "refused"}.get(case, "completed")
    expected = dict(operation="run-1", job="job-1", attempt="try-1", build="e"*64,
                    kind=kind, case=case, roles={k: v["actor"] for k, v in baseline.items()}, baseline=baseline)
    receipt = dict(deepcopy(expected), outcome=outcome, action=action, final=deepcopy(baseline),
                   settled=True, order=[1, 5, 7, 8])
    return receipt, expected


class TestGuard(unittest.TestCase):
    def check(self, r, e, seen, clean):
        self.assertIs(observed(r, e), seen)
        self.assertIs(restored(r, e), clean)

    def test_all_cases_and_no_side_effects(self):
        for case in CASES:
            r, e = fixture(case)
            before = deepcopy((r, e))
            self.check(r, e, True, True)
            self.assertEqual((r, e), before)

    def test_abort_never_observed_and_needs_independent_recovery(self):
        for case in CASES:
            r, e = fixture(case)
            r.update(outcome="aborted", action=None)
            self.check(r, e, False, True)
            r["settled"] = False
            self.check(r, e, False, False)
            r.update(settled=True, action={"passed":True})
            self.check(r, e, False, False)

    def test_settlement_does_not_prove_observation_or_vice_versa(self):
        for case in CASES:
            r, e = fixture(case)
            r["settled"] = False
            self.check(r, e, True, False)
            r["settled"] = 1
            self.check(r, e, False, False)
        r, e = fixture("exchange")
        r["action"]["state"] = deepcopy(r["baseline"])
        self.check(r, e, False, True)

    def test_missing_ambiguous_or_extra_fields(self):
        for case in CASES:
            r, e = fixture(case)
            for source in (r, e):
                for k in list(source):
                    value = source.pop(k)
                    self.check(r, e, False, False)
                    source[k] = value
                source["passed"] = True
                self.check(r, e, False, False)
                del source["passed"]
            for obj in (r["action"], r["baseline"], r["final"], r["roles"]):
                for k in list(obj):
                    value = obj.pop(k)
                    self.check(r, e, False, False)
                    obj[k] = value
            r["action"] = {"passed":True}
            self.check(r, e, False, False)
        for bad in (None, True, 1, "ok", [], {}):
            self.check(bad, e, False, False)
            self.check(r, bad, False, False)

    def test_foreign_authority_attempt_actor_or_baseline(self):
        for k, value in (("operation","else"), ("job","else"), ("attempt","else"),
                         ("build","4"*64), ("kind","equip"), ("case","cancel_pre_accept"),
                         ("roles",{"first":"2", "second":"1"})):
            r, e = fixture("exchange")
            r[k] = value
            self.check(r, e, False, False)
        for section in ("baseline", "final"):
            r, e = fixture("exchange")
            r[section]["first"]["actor"] = "2"
            self.check(r, e, False, False)

    def test_order_digest_tokens_and_numeric_types(self):
        for key, value in (("order",[1,2,2,4]), ("order",[3,2,5,8]), ("order",[True,2,3,4]),
                           ("order",[0,2,3,4]), ("order",[1,2,3,2**63]), ("order",[1,2,3]),
                           ("attempt",""), ("operation","bad token"), ("build","0"*64),
                           ("build","A"*64), ("case","unknown")):
            r, e = fixture("equip")
            r[key] = value
            if key in e:
                e[key] = value
            self.check(r, e, False, False)

    def test_invalid_even_when_both_baselines_agree(self):
        for key, value in (("inventory","2"), ("item","12"), ("item","22"), ("item","0"),
                           ("item","01"), ("item",str(2**63)), ("item","+1"), ("item",42),
                           ("parent","12"), ("open",0), ("arrangement",-1.0)):
            r, e = fixture("exchange")
            for state in (r["baseline"], e["baseline"], r["final"]):
                state["first"][key] = value
            self.check(r, e, False, False)

    def test_exchange_requires_two_swapped_items_both_completions_and_no_money(self):
        for patch in ({"money_events":1}, {"money_events":False}, {"completions":["1","1"]},
                      {"completions":["1"]}, {"completions":["1","3"]}):
            r, e = fixture("exchange")
            r["action"].update(patch)
            self.check(r, e, False, True)
        for field, value in (("item","21"), ("parent","12"), ("open",True), ("arrangement",4)):
            r, e = fixture("exchange")
            r["action"]["state"]["first"][field] = value
            self.check(r, e, False, True)
            r, e = fixture("exchange")
            r["final"]["first"][field] = "22" if field == "item" else value
            self.check(r, e, True, False)

    def test_cancel_needs_both_begins_offers_one_intent_one_send_and_both_notices(self):
        for index in range(8):
            r, e = fixture("cancel_pre_accept")
            r["action"]["events"].pop(index)
            self.assertIs(observed(r, e), False)
        for index, key, bad in ((0,"partner","1"), (2,"item","22"), (3,"kind","accept"),
                                (4,"kind","timeout"), (5,"actor","2"), (6,"actor","1"),
                                (7,"kind","complete")):
            r, e = fixture("cancel_pre_accept")
            r["action"]["events"][index][key] = bad
            self.assertIs(observed(r, e), False)
        for name in ("accepts","verifies","completions","money_events","transfers"):
            r, e = fixture("cancel_pre_accept")
            r["action"][name] = 1
            self.assertIs(observed(r, e), False)
        r, e = fixture("cancel_pre_accept")
        for i in (0,2,6):
            rows = r["action"]["events"]
            rows[i], rows[i+1] = rows[i+1], rows[i]
        self.check(r, e, True, True)
        r["final"]["second"]["open"] = True
        self.check(r, e, True, False)
        r["outcome"] = "completed"
        self.check(r, e, False, False)

    def test_no_credit_for_occupied_slot_send_or_unknown_denial(self):
        for field, bad in (("commands",1), ("commands",False), ("reason","server_denied")):
            r, e = fixture("occupied_preflight")
            r["action"][field] = bad
            self.check(r, e, False, True)
        for slots in ([], None, ["21"], ["1"], ["23","24"]):
            r, e = fixture("occupied_preflight")
            for state in (r["baseline"], e["baseline"], r["action"]["state"], r["final"]):
                state["wearer"]["hold_r"] = slots
            self.check(r, e, False, False)
        r, e = fixture("occupied_preflight")
        r["final"]["wearer"]["hold_r"] = []
        self.check(r, e, True, False)

    def test_exact_hand_and_inventory_return(self):
        for field, bad in (("arrangement",0), ("hold_r",["21","22"]), ("hold_r",[]),
                           ("item","91"), ("parent","11")):
            r, e = fixture("equip")
            r["action"]["state"]["wearer"][field] = bad
            self.check(r, e, False, True)
        r, e = fixture("equip")
        r["final"] = deepcopy(r["action"]["state"])
        self.check(r, e, True, False)

    def test_only_reciprocal_duel_and_one_nonlethal_attributed_hit(self):
        for case in ("duel", "strike"):
            r, e = fixture(case)
            r["action"]["state"]["target"]["duels"] = []
            self.check(r, e, False, True)
        for field, value in (("attacks",2), ("hits",True), ("defender","1"), ("source","3"),
                             ("damage",0), ("damage",100), ("damage",6), ("damage",7.0)):
            r, e = fixture("strike")
            r["action"][field] = value
            self.check(r, e, False, True)
        r, e = fixture("duel")
        r["action"]["attacks"] = 1
        self.check(r, e, False, True)

    def test_both_original_hp_recovered_no_effect_repeat_or_duel(self):
        for actor in ("attacker", "target"):
            for k, value in (("hp",89), ("combat",True), ("duels",["2"]), ("effects",1),
                             ("queued",1), ("auto",True), ("effects",False)):
                r, e = fixture("strike")
                r["final"][actor][k] = value
                self.check(r, e, True, False)

    def test_gift_needs_explicit_null_and_one_original_item(self):
        for role, item in (("first",None), ("first","12"), ("second","22"), ("second","")):
            r, e = fixture("gift")
            for state in (r["baseline"], e["baseline"], r["final"]):
                state[role]["item"] = item
            self.check(r, e, False, False)
        r, e = fixture("gift")
        for state in (r["baseline"], e["baseline"], r["final"]):
            del state["second"]["item"]
        self.check(r, e, False, False)
        r, e = fixture("gift")
        r["case"] = e["case"] = "exchange"
        self.check(r, e, False, False)

    def test_gift_requires_transfer_and_distinct_verified_return(self):
        for role, key, value in (("first","item","21"), ("second","item",None),
                                 ("second","parent","11"), ("first","parent",None)):
            r, e = fixture("gift")
            r["action"]["state"][role][key] = value
            self.check(r, e, False, True)
        r, e = fixture("gift")
        r["final"] = deepcopy(r["action"]["state"])
        self.check(r, e, True, False)
        r, e = fixture("gift")
        r["action"]["completions"] = ["1"]
        self.check(r, e, False, True)

    def test_capture_is_zero_input_and_matches_only_bound_viewer(self):
        for field, value in (("actor","2"), ("surface","e"*64), ("panel","d"*64),
                             ("input","f"*64), ("inputs",1), ("inputs",False)):
            r, e = fixture("capture")
            r["action"][field] = value
            self.check(r, e, False, True)
        for field, value in (("surface","e"*64), ("input","c"*64), ("panel","f"*64),
                             ("keys_down",1), ("buttons_down",1), ("pending",1)):
            r, e = fixture("capture")
            r["final"]["viewer"][field] = value
            self.check(r, e, True, False)

    def test_capture_needs_positive_reference_match_with_consistent_counts(self):
        for bad in ({"verdict":"ambiguous"}, {"verdict":"invalid"}, {"verdict":"mismatch"},
                    {"changed":True}, {"changed":-1}, {"changed":100}, {"changed":101},
                    {"pixels":False}, {"pixels":0}, {"pixels":42.0}, {"extra":0}):
            r, e = fixture("capture")
            r["action"]["comparison"].update(bad)
            self.check(r, e, False, True)
        r, e = fixture("capture")
        r["action"]["comparison"]["changed"] = 1
        self.check(r, e, True, True)
        del r["action"]["comparison"]["pixels"]
        self.check(r, e, False, True)

    def test_graphical_requires_paired_input_and_approved_comparison(self):
        for k, value in (("down",True), ("up",0), ("down",2), ("before","unverified"),
                         ("after","flat"), ("changed",0), ("surface","f"*64), ("panel","a"*64)):
            r, e = fixture("escape")
            r["action"][k] = value
            self.check(r, e, False, True)
        for k, value in (("surface","f"*64), ("input","f"*64), ("panel","f"*64),
                         ("keys_down",1), ("buttons_down",1), ("pending",1)):
            r, e = fixture("escape")
            r["final"]["viewer"][k] = value
            self.check(r, e, True, False)


if __name__ == "__main__":
    unittest.main()
