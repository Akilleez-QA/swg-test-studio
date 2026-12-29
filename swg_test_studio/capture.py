"""Offline, bounded analysis of one normalized operator receipt. Never releases a slot."""
import json
from pathlib import Path
import re
import shutil
import subprocess

from .contact import assess
from .model import exact, loads
from .pair_trace import correlate
from .release_trace import released


_LIMIT = 1024 * 1024
_ALIASES = json.loads(Path(__file__).with_name("capture_aliases.json").read_text(encoding="utf8"))
_CASES = {"contact-idle", "contact-active", "communication", "crossing", "outpost"}
_COMMON = ("build", "attempt", "impact", "source", "defender", "weapon_index", "projectile_index")


def _contact(receipt):
    data = receipt["data"]
    exact(data, ("pilot", "target", "impact", "server", "cleanup", "authorities"), "contact")
    impact, server = data["impact"], data["server"]
    status = assess(server)
    joined = (correlate(data["pilot"], data["target"], impact) and
              status != "incomplete" and impact["build"] == receipt["build"] and
              impact["attempt"] == receipt["attempt"] and
              all(server[key] == impact[key] for key in _COMMON) and
              server["callback"]["shooter"] == impact["shooter"])
    result = dict(verdict="incomplete", correlated=joined, contact=status if joined else "incomplete",
                  pilot_clear=False, target_clear=False)
    if not joined:
        return result
    cleanup = data["cleanup"]
    exact(cleanup, ("pilot", "target"), "role releases")
    authorities = data["authorities"]
    exact(authorities, ("pilot", "target", "drain"), "role authorities")
    drain = authorities["drain"]
    exact(drain, ("pid", "authority"), "drain authority")
    if (type(drain["pid"]) is not int or drain["pid"] != server["drain"]["pid"]
            or drain["authority"] != authorities["target"]):
        return result
    # A callback on the defender is not a pilot authority observation.
    # Bind distinct process lifetimes independently in the operator receipt.
    for role, actor in (("pilot", "shooter"), ("target", "defender")):
        rows = cleanup[role]
        result[role + "_clear"] = (released(rows) and rows[0]["actor"] == impact[actor] and
            rows[0]["alias"] == role and rows[0]["attempt"] == receipt["attempt"] and
            rows[0]["authority"] == authorities[role])
    if result["pilot_clear"] and result["target_clear"] and status != "forwarded":
        result["verdict"] = "match" if status == receipt["family"].split("-")[-1] else "mismatch"
    return result


def _classify(family, data):
    node = shutil.which("node")
    if not node:
        raise ValueError("Node 24 required")
    child = subprocess.run([node, str(Path(__file__).with_name("review.mjs"))], env={},
                           input=json.dumps(dict(family=family, data=data), allow_nan=False).encode(),
                           capture_output=True, timeout=5)
    status = child.stdout.decode("ascii")
    if child.returncode or status not in {"match", "mismatch", "incomplete", "invalid", "crossed", "missing"}:
        raise ValueError("Invalid capture result")
    return dict(verdict=status)


def review_stream(stream):
    """The tester attests provenance externally. A consistent receipt cannot certify a ticket."""
    result = {"event": "capture_review", "scope": "offline_evidence_only", "verdict": "invalid"}
    try:
        raw = stream.read(_LIMIT + 1)
        receipt = loads(raw.decode("utf8"), max_bytes=_LIMIT)
        exact(receipt, ("family", "build", "attempt", "evidence_sha256", "complete", "data"), "review")
        family = _ALIASES.get(receipt["family"], receipt["family"])
        if (family not in _CASES or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", receipt["attempt"])
                or not all(re.fullmatch(r"[0-9a-f]{64}", receipt[k]) and int(receipt[k], 16)
                           for k in ("build", "evidence_sha256"))):
            return result
        result["family"] = receipt["family"]
        if receipt["complete"] is not True:
            return dict(result, verdict="incomplete")
        if family.startswith("contact-"):
            result.update(_contact(dict(receipt, family=family)))
        else:
            result.update(_classify(family, receipt["data"]))
    except (ValueError, TypeError, OverflowError, RecursionError, OSError, subprocess.SubprocessError):
        # Do not reproduce private keys, stream contents, subprocess paths or error messages.
        return result
    return result
