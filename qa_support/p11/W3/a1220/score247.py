"""Offline only. Supply one bounded prefiltered CustomerService stream as JSON on stdin."""
import json
import re
import sys

SOURCES = ('grantGcwPointsToRegion', 'FactionalPresence')
SIDE = r'(imperial|rebel)'
REGION = r'([A-Za-z0-9_.-]{1,96})'
ACTOR = r'([1-9][0-9]{0,18})'
NUM = r'(-?(?:0|[1-9][0-9]{0,18}))'
SRC = '(' + '|'.join(SOURCES) + ')'
STOCK = re.compile(rf'GcwScore: {SIDE} {REGION} {NUM} \(from {SRC} - {ACTOR}\)')
QA = re.compile(rf'QA247 {SIDE} {REGION} {SRC} {ACTOR}' + (' ' + NUM) * 5)
LIMIT = 65536


def require(ok):
    if not ok:
        raise ValueError('unverified input')


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def read(raw):
    require(isinstance(raw, bytes) and len(raw) <= LIMIT)
    d = json.loads(raw.decode('ascii'), object_pairs_hook=unique)
    require(isinstance(d, dict) and set(d) == {
        'build', 'side', 'region', 'recipient', 'mode', 'outside', 'inside'})
    require(re.fullmatch('[a-f0-9]{12,64}', d['build']))
    require(re.fullmatch(SIDE, d['side']) and re.fullmatch(REGION, d['region']))
    require(re.fullmatch(ACTOR, d['recipient']) and int(d['recipient']) < 2**63)
    require(d['mode'] in ('stock', 'qa'))
    result = {k: d[k] for k in ('build', 'side', 'region', 'mode')}
    end = -1
    for phase, expected_pct in [('outside', 0), ('inside', 22)]:
        w = d[phase]
        require(isinstance(w, dict) and set(w) == {'first','last','complete','records'})
        require(type(w['first']) is type(w['last']) is int and
                end < w['first'] <= w['last'] < 2**63)
        require(type(w['complete']) is bool)
        require(isinstance(w['records'], list) and len(w['records']) <= 32)
        end = w['first'] - 1
        groups = {s: [] for s in SOURCES}
        for pair in w['records']:
            require(isinstance(pair, list) and len(pair) == 2)
            cursor, payload = pair
            require(type(cursor) is int and end < cursor <= w['last'])
            end = cursor
            require(isinstance(payload, str) and len(payload) <= 384)
            match = (QA if d['mode'] == 'qa' else STOCK).fullmatch(payload)
            require(match)
            if d['mode'] == 'stock':
                side, region, logged, source, actor = match.groups()
                require(-2**31 <= int(logged) < 2**31)
                row = dict(logged32=int(logged), original=None, defender=None,
                           percent=None, hq=None, delta=None, arithmetic=None)
            else:
                side, region, source, actor, *fields = match.groups()
                a, defender, pct, hq, delta = map(int, fields)
                require(0 < a < 2**31 and 0 <= pct < 2**31 and
                        all(-2**63 <= x < 2**63 for x in (defender, hq, delta)))
                require(a + defender + hq == delta)
                comparable = defender == 0 and pct == expected_pct
                expected = max(1, a * expected_pct // 100) if expected_pct else 0
                row = dict(original=a, defender=defender, percent=pct, hq=hq,
                           delta=delta, arithmetic=(hq == expected if comparable else None))
            require((side, region, actor) == (d['side'], d['region'], d['recipient']))
            groups[source].append(row)
        end = w['last']
        result[phase] = {s: dict(count=len(rows), complete=w['complete'],
                            observation=rows[0] if w['complete'] and len(rows)==1 else None)
                         for s, rows in groups.items()}
    return result


if __name__ == '__main__':
    try:
        print(json.dumps(read(sys.stdin.buffer.read(LIMIT + 1)), allow_nan=False))
    except (ValueError, TypeError, RecursionError):
        print('{"observation":null,"reason":"invalid-or-unbound-input"}')
        sys.exit(2)
