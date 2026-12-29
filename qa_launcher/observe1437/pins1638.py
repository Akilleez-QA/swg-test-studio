"""Only a verified successor package supplies build1638. No fallback to M34."""
from re import fullmatch
import build1638

_FIELDS=('generation','native','setup','auto766','player_utility','combat_base','xp')
def pins():
    rows=build1638.verified_static()
    if type(rows) is not dict or any(type(rows.get(k)) is not str or
            not fullmatch('[0-9a-f]{64}',rows[k]) or len(set(rows[k]))==1 for k in _FIELDS):
        raise ValueError('718-credit-manifest')
    values=tuple(rows[k] for k in _FIELDS)
    excluded=build1638.verified_predecessor()
    if (type(excluded) is not dict or set(excluded)!={'generation','auto766','player_utility'}
        or any(type(v) is not str or not fullmatch('[0-9a-f]{64}',v) or len(set(v))==1 for v in excluded.values())
        or len(set(excluded.values()))!=3 or len(set(values))!=len(values) or
        set(values).intersection(excluded.values())):
        raise ValueError('718-credit-predecessor')
    return values
BOUND=pins()
GEN,NATIVE,SETUP,AUTO,PLAYER,COMBAT,XP=BOUND
def current():
    if pins()!=BOUND:
        raise ValueError('718-credit-deployment-drift')
