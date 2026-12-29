"""Pure comparison of complete measured images. No filesystem or deployment access."""
import re


def _check(ok, label):
    if not ok:
        raise ValueError(label)


def _row(row):
    _check(set(row) == {"sha256", "bytes", "mode", "uid", "gid"}, "metadata fields")
    _check(all(type(row[k]) is int and row[k] >= 0 for k in ("uid", "gid", "bytes")),
           "numeric metadata")
    _check(isinstance(row["mode"], str) and re.fullmatch(r"0[0-7]{3}", row["mode"]), "mode")
    _check(isinstance(row["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
           "digest")


def verify_delta(before, after, replacements, additions, *, indexes):
    """All four maps use path -> {sha256, bytes, uid, gid, mode}.

    before and after include retained, supplemental and excluded controls.
    replacements and additions are independently approved forward rows.
    indexes maps each domain to its expected forward path -> digest mapping.
    Verify prior absences and complete source coverage independently before use.
    """
    old, changed, new = set(before), set(replacements), set(additions)
    _check(changed <= old and not new & old, "prior membership")
    _check(set(after) == old | new, "unexpected image membership")
    for rows in (before, after, replacements, additions):
        for row in rows.values():
            _row(row)
    for path in old - changed:
        _check(before[path] == after[path], "untouched file drift")
    for path, expected in replacements.items():
        _check(after[path] == expected, "replacement drift")
        _check(all(before[path][key] == expected[key] for key in ("uid", "gid", "mode")),
               "original metadata drift")
    for path, expected in additions.items():
        _check(after[path] == expected, "addition drift")
    _check(bool(indexes), "missing indexes")
    for domain in indexes.values():
        _check(bool(domain) and all(k in after and after[k]["sha256"] == v
                                   for k, v in domain.items()), "index mismatch")
