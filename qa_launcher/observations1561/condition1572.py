"""Passive projection for already validated host.Window.run receipts only.
Never use these labels as authority to cast or to certify a delivery.
"""
_NAMES = {"0": "None", "1": "Good", "2": "Worn", "3": "Shredded"}
_EVENT = {"true": True, "false": False}


def project1572(gear, bound=None, taken=None):
    """Pass only successful bank(), verified setup bound and matched taken map.
    None is unavailable. No extra reads. No identifiers in the output.
    """
    out = dict(bank_count=None, bank_condition=None, bank_event2011=None,
               bound_condition=None, bound_event2011=None, selection_condition=None,
               selection_event2011=None, event_converted=None)
    if gear is None:
        return out
    count = gear["count"]
    if type(count) is not int or not 0 < count <= 2147483647:
        raise ValueError("617-bank-count")
    out.update(bank_count=count, bank_event2011=False)
    if bound is None:
        return out
    if (set(bound) != {"subject", "pole", "bait", "cast", "expires", "sha"}
            or bound["cast"] != "1" or bound["pole"] != gear["pole"]
            or bound["bait"] != gear["bait"]):
        raise ValueError("617-bound-link")
    # setup.json phase bound is produced only after the stock FS_CAST check.
    out.update(bound_condition="Good", bound_event2011=False)
    if taken is None:
        return out
    if any(taken.get(k) != v for k, v in bound.items()):
        raise ValueError("617-taken-link")
    if taken.get("stage") not in ("selection", "delivered", "converted-delivered"):
        return out
    out["selection_condition"] = _NAMES.get(taken.get("status"))
    out["selection_event2011"] = _EVENT.get(taken.get("event"))
    out["event_converted"] = _EVENT.get(taken.get("eventConverted"))
    return out
