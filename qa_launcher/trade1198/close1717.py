"""Public diagnostics only. Input is Connection.closes after private ownership checks."""

_PRIOR = frozenset(('connecting', 'authorizing', 'selecting', 'loading', 'ready', 'leaving'))
_END = frozenset(('loggedOut', 'closed', 'cancelled', 'disconnected', 'logoutTimeout',
                  'sceneTimeout', 'gameProtocol'))


def _flag(value):
    return value if type(value) is bool else None


def _frame(value, allowed):
    return value if type(value) is str and value in allowed else None


def project1717(closes):
    """No close is unknown. Never derive a lane's state from the other or the process."""
    result = {'actor': None, 'partner': None}
    if type(closes) is not dict:
        return result
    for role in result:
        row = closes.get(role)
        if type(row) is dict:
            result[role] = {
                'leave_requested': _flag(row.get('leave_requested')),
                'world_entered': _flag(row.get('world_entered')),
                'previous_frame': _frame(row.get('previous_frame'), _PRIOR),
                'frame': _frame(row.get('frame'), _END),
            }
    return result
