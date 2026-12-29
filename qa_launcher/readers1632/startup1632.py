"""Single passive projection of a trusted normal-startup receipt. No settings I/O.

The supervisor supplies authenticate(record, keys), returning None or one
verified, scoped snapshot. Its loader binds the same startup, loaded revision,
effective winner after includes and overrides, and independent activity facts.
Never supply an unverified mapping or a file of default values as the loader.
"""
import re

CONFIG = 'e1394ae0e38ec0f2f5d069558393ed7aa8dc72f7'
BLOB = 'bdc57b3e3501b3d611c4513380c0d3a6fa7dd54a'
HOLIDAYS = (
    ('GameServer.halloweenYear', 'GameServer.halloween'),
    ('GameServer.empiredayYear', 'GameServer.empireday_ceremony'),
    ('GameServer.lifedayYear', 'GameServer.lifeday'),
    ('GameServer.lovedayYear', 'GameServer.loveday'),
)
KEYS = tuple(k for pair in HOLIDAYS for k in pair) + (
    'GameServer.fanFaire2011', 'Custom.seventhAnniversaryStage', 'GameServer.superFanSpringFever')
TICKETS = ('SWG-567',)*8 + ('SWG-579','SWG-639','SWG-920')


def _pin(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) and int(value,16) != 0


def _flag(value):
    return value if type(value) is bool else None


def _field(key, row):
    present = _flag(row.get('present'))
    override = _flag(row.get('siteOverride'))
    value = row.get('value') if present is True else None
    result = dict(present=present, siteOverride=override)
    if key.endswith('Year'):
        # Expose only presence and agreement with the published 'all' selector.
        result['all'] = value == 'all' if type(value) is str else None
        expected, actual = True, result['all']
    elif key == 'Custom.seventhAnniversaryStage':
        result['value'] = value if type(value) is str and value in ('off','all','1','2','3','4','5','6','7') else None
        expected, actual = 'off', result['value']
    else:
        result['value'] = _flag(value)
        expected, actual = False, result['value']
    checks = [('present', True, present), ('effective', expected, actual)]
    if key in (switch for _,switch in HOLIDAYS):
        result['active'] = _flag(row.get('active'))
        checks.append(('active',False,result['active']))
    if override is None:
        checks.append(('siteOverride','known',None))
    return result, checks


def read(record, *, authenticate):
    """Return bounded observations, never a gameplay verdict or control signal."""
    snapshot = authenticate(record, KEYS)
    out = dict(build=None, generation=None, evidence=None, config=None, fields={},
               tickets={ticket:'unknown' for ticket in TICKETS}, first=None)
    if not isinstance(snapshot, dict):
        out['first'] = dict(field='startup.authentication', expected=True, actual=None)
        return out
    for key in ('build','generation','evidence'):
        if not _pin(snapshot.get(key)):
            out['first'] = dict(field='startup.'+key,expected='verified digest',actual=None)
            return out
        out[key] = snapshot[key]
    for key,expected in (('normalStartup',True),('postOverrides',True),('config',CONFIG),('baseBlob',BLOB)):
        actual = snapshot.get(key)
        if type(actual) is not type(expected) or actual != expected:
            out['first'] = dict(field='startup.'+key,expected=expected,
                                actual=_flag(actual) if type(expected) is bool else (
                                    'different' if type(actual) is str else None))
            return out
    out['config'] = CONFIG
    fields = snapshot.get('fields')
    if type(fields) is not dict or not fields.keys() <= set(KEYS):
        out['first'] = dict(field='startup.fields', expected='scoped readback', actual=None)
        return out
    out['tickets'] = dict.fromkeys(TICKETS, 'matches')
    for ticket,key in zip(TICKETS,KEYS):
        row = fields.get(key)
        projection,checks = _field(key,row if type(row) is dict else {})
        out['fields'][key] = projection
        status = out['tickets'][ticket]
        for name,expected,actual in checks:
            if actual == expected:
                continue
            if out['first'] is None:
                out['first'] = dict(ticket=ticket,field=key+'.'+name,expected=expected,actual=actual)
            if actual is not None:
                status = 'differs'
            elif status == 'matches':
                status = 'unknown'
        out['tickets'][ticket] = status
    return out
