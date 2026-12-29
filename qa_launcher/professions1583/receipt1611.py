"""Private W9 setup only. Call after authenticating the original raw envelope."""
import base64
import json
import math
import zlib


def _check(ok):
    if not ok:
        raise ValueError('m404-receipt-encoding')


def _unique(items):
    result = dict(items)
    _check(len(result) == len(items))
    return result


def _number(text):
    value = float(text)
    _check(math.isfinite(value))
    return value


def split1611(receipt):
    """Return (strict Medic view, private W10 setup). Never hash either projection."""
    _check(type(receipt) is dict and receipt.get('recipe') == 'medic404'
           and receipt.get('status') in ('hold', 'ready') and 'profession1583' not in receipt)
    view = dict(receipt)
    if 'profession1611' not in view:
        _check(view['status'] == 'hold')
        return view, dict(view)
    token = view.pop('profession1611')
    _check(type(view.get('m404')) is dict)
    if token is None:
        _check(view['status'] == 'hold')
        return view, dict(view, profession1583=None)
    _check(type(token) is str and 0 < len(token) <= 4096)
    data = base64.b64decode(token, validate=True)
    _check(base64.b64encode(data).decode('ascii') == token)
    reader = zlib.decompressobj()
    try:
        text = reader.decompress(data, 16385)
    except zlib.error as exc:
        raise ValueError('m404-receipt-encoding') from exc
    _check(len(text) <= 16384 and reader.eof and not reader.unused_data and not reader.unconsumed_tail)
    obs = json.loads(text.decode('ascii'), object_pairs_hook=_unique, parse_float=_number, parse_constant=_number)
    _check(type(obs) is dict and set(obs) == {
        'template','profession','progression','expertise','equipment','context','gear1597'})
    for key in ('progression','expertise','equipment','context'):
        pair = obs[key]
        _check(pair is None or type(pair) is dict and set(pair) == {'before','after'})
    _check(obs['gear1597'] is None or type(obs['gear1597']) is dict)
    return view, dict(view, profession1583=obs)
