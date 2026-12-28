"""Check one complete, normalized worker server lifecycle. No I/O or slot release."""

__all__ = ["released"]

_STAGES = ("session_in", "pending", "session_out", "persisted", "released")
_BINDING = ("alias", "attempt", "actor", "authority")
_COMMON = frozenset((*_BINDING, "kind", "seq"))
_REQUIRED = ("complete", "unload_originated", "client_clear", "world_clear", "pending_clear")
_FINAL = _COMMON.union(_REQUIRED, ("transfer", "reconnect"))


def _token(value):
    return (
        type(value) is str
        and 1 <= len(value) <= 128
        and value.isascii()
        and value[0].isalnum()
        and all(c.isalnum() or c in "._:-" for c in value)
    )


def released(events) -> bool:
    """Require five ordered server records for one attempt on one authority.

    Each dict carries kind, increasing source seq and four opaque binding
    tokens. Only the final record carries positive unload and clearance
    checks, full-window coverage and explicit transfer/reconnect negatives.
    The caller must authenticate the source and compare bindings against
    the expected attempt independently. Never infer clearance from silence.
    """
    if type(events) is not list or len(events) != len(_STAGES):
        return False

    expected = None
    previous = -1
    for row, stage in zip(events, _STAGES):
        fields = _FINAL if stage == "released" else _COMMON
        if type(row) is not dict or len(row) != len(fields):
            return False
        if any(type(k) is not str for k in row) or row.keys() != fields:
            return False
        if type(row["kind"]) is not str or row["kind"] != stage:
            return False
        seq = row["seq"]
        if type(seq) is not int or not previous < seq < 2**63:
            return False
        previous = seq

        binding = tuple(row[k] for k in _BINDING)
        if not all(_token(value) for value in binding):
            return False
        if expected is None:
            expected = binding
        elif binding != expected:
            return False

    final = events[-1]
    return (
        all(final[key] is True for key in _REQUIRED)
        and final["transfer"] is False
        and final["reconnect"] is False
    )
