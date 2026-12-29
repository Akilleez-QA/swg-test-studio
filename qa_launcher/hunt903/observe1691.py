"""Same consumed hunt control only. Studio authenticates and binds the authority first."""
import re
from .project import NAMES, project

SETUP = "6b9e428048e96c5f3f14142511e3e3ec9675f6f410c9966851a032f19846beb5"


def observe(receipt, *, authenticated_control, expected_control_sha, verified_sources=None):
    """verified_sources is optional authenticated startup evidence for this exact control.
    Never pass a file-only or inferred winner. The digest binds the parent control.
    """
    if (type(expected_control_sha) is not str or
            not re.fullmatch("[a-f0-9]{64}", expected_control_sha) or
            receipt.get("control_sha") != expected_control_sha):
        raise ValueError("904 control digest mismatch")
    out = project(receipt, authenticated_control=authenticated_control, expected_setup=SETUP)
    present = receipt.get("hunt903_present")
    if type(present) is not list or len(present) != 4 or any(type(x) is not bool for x in present):
        raise ValueError("missing or invalid runtime presence")
    sources = {}
    if verified_sources is not None:
        if (verified_sources.get("control_sha") != expected_control_sha or
                verified_sources.get("setup") != SETUP):
            raise ValueError("unbound source evidence")
        sources = verified_sources["winners"]
        if type(sources) is not dict or set(sources) != set(NAMES):
            raise ValueError("invalid source keys")
    details = {}
    holds = []
    if out["active"] != (out["running"] and out["enabled"]):
        holds.append("inconsistent Endgame state")
    if not out["inactive_control"]:
        holds.append("inactive control unavailable")
    for key, found in zip(NAMES, present):
        value = out["percent"][key]
        if not found and value is not None:
            raise ValueError("rate without key " + key)
        status = "absent" if not found else "unresolved" if value is None else "measured"
        source = sources.get(key, "unknown")
        if source not in ("unknown", "localOptions", "override", "absent"):
            raise ValueError("unsupported winner " + key)
        if source != "unknown" and ((source == "absent") == found or
                                    (source == "localOptions" and value != 5)):
            holds.append(key + " source conflict")
        if status != "measured":
            holds.append(key + " " + status)
        elif value != 5:
            holds.append(key + " differs from 5")
        if source in ("unknown", "override"):
            holds.append(key + " winner " + source)
        details[key] = dict(status=status, winner=source)
    return dict(out, evidence=details, holds=holds)
