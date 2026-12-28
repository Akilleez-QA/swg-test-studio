"""Project only bounded protocol categories. Never expose UI data in a result."""
from swg_test_studio.pull_board import require

_ALLOWED = {
    "reason": frozenset("""
        after-action unsupported-decode malformed object-associated range-associated location-associated
        stale-or-duplicate changed-page no-subscription mixed-subscriptions subscription-shape unknown-callback
        producer-mismatch consequential template-mismatch unbound-update unsupported-or-associated
        unknown-or-interactive out-of-context-receipt
    """.split()),
    "template": frozenset("list message input other".split()),
    "callback": frozenset("""
        display quest payment generic veteran transfer voucher chronicles mixed other none
    """.split()),
    "event": frozenset(("create", "update")),
}


def project(row):
    require(type(row) is dict and row.keys() == _ALLOWED.keys() and
            all(type(row[k]) is str and row[k] in allowed for k, allowed in _ALLOWED.items()),
            "Invalid dialog category")
    return {k: row[k] for k in _ALLOWED}
