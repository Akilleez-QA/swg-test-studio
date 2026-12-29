"""Passive bridge from authenticated clock samples to W5/W7. No wall clock reads."""
from fractions import Fraction
from math import ceil, floor, isfinite

MAX = 2**53 - 1

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def micro(x):
    require(type(x) is int and 0 <= x <= MAX, 'unsafe client microseconds')
    return x

def server(x):
    require(type(x) in (int, float) and 0 <= x <= MAX / 1e6 and isfinite(x), 'server seconds')
    return Fraction(str(x)) * 1000000

def tag(x):
    return isinstance(x, str) and bool(x.strip())

def produce(record, kind):
    require(kind in ('ampule','grenade'), 'leg')
    toolbar, leg = record['toolbar'], record[kind]
    b, w, m = toolbar['binding'], toolbar['observations'][kind], leg['alignment']
    require(m['binding'] == leg['binding'] == b and m['continuous'] is True and
            m['independent'] is True and m['domain'] == b['clock'], 'binding or continuity')
    scope = {k:m[k] for k in ('domain','authority','lifetime')}
    require(all(map(tag, scope.values())), 'clock identity')
    ppm = micro(m['maxDriftPpm'])
    require(ppm < 1000000, 'clock rate')
    rate = Fraction(ppm, 1000000)
    # Each interval brackets the same server instant on the client clock.
    # Include native timestamp granularity in the supplied bounds.
    pairs = m['pairs']
    require(type(pairs) is list and len(pairs)>=2, 'independent bracketing samples')
    points, seen = [], set()
    for p in pairs:
        require(all(p[k]==v for k,v in scope.items()) and tag(p['id']) and p['id'] not in seen,
                'sample scope or duplicate')
        seen.add(p['id'])
        t = server(p['seconds'])
        a,z = micro(p['beforeUs']),micro(p['afterUs'])
        require(a<=z, 'sample interval')
        lo,hi = a-t,z-t
        if points:
            prev,l,h = points[-1]
            require(t>prev and a>last, 'reordered or overlapping samples')
            drift = (t-prev)*rate
            lo,hi = max(lo,l-drift),min(hi,h+drift)
            require(lo<=hi, 'inconsistent clock pairs')
        points.append((t,lo,hi))
        last=z
    start, stop = points[0][0],points[-1][0]
    def bounds(t):
        require(start<=t<=stop,'unbracketed receipt')
        return (max(l-rate*abs(t-x) for x,l,h in points),
                min(h+rate*abs(t-x) for x,l,h in points))
    # Bound every offset within the covered interval, not just its endpoints.
    lo=max(l-rate*max(x-start,stop-x) for x,l,h in points)
    hi=min(h+rate*max(x-start,stop-x) for x,l,h in points)
    quant=micro(m['receiptErrorUs'])
    for phase,event in [('initial',w['execution']),('reuse',w['reuse'])]:
        receipt=leg[phase+'Receipt']
        row=receipt['server']
        require(row['authorityVerified'] is True and row['authority']==scope['authority']
                and row['lifetime']==scope['lifetime'] and row['attempt']==b['attempt']
                and event['binding']==b and event['id']==receipt['gate']['cast'], 'receipt identity')
        for key in ('frame','execute','commitFrame'):
            t=server(row[key])
            low,high=bounds(t)
            if key!='execute':
                stamp=micro(event['startUs' if key=='frame' else 'endUs'])
                require(t+low-quant<=stamp<=t+high+quant, 'execution projection mismatch')
    frames=w['retained']['frames']
    spans=m['frames']
    require(type(spans) is list and len(spans)==len(frames)==len(w['frames'])>0,
            'incomplete frame coverage')
    early=late=0
    last=-1
    for frame,span,accepted in zip(frames,spans,w['frames']):
        require(frame==accepted['frame'] and frame['binding']==b and frame['cast']==w['execution']['id']
                and span['id']==frame['id'] and span['captureSha256']==frame['captureSha256']
                and span['domain']==scope['domain'], 'frame identity')
        a,z,t=micro(span['beforeUs']),micro(span['afterUs']),micro(frame['us'])
        require(last<a<=t<=z and pairs[0]['afterUs']<=a and z<=pairs[-1]['beforeUs'],
                'unordered or uncovered frame interval')
        last=z
        early,late=max(early,t-a),max(late,z-t)
    # For a measured frame t in [t-early,t+late], W5 subtracts this
    # effective offset from t. The two uncertainty directions reverse.
    lower,upper=floor(lo-quant-late),ceil(hi+quant+early)
    require(-MAX<=lower<=upper<=MAX,'offset range')
    return dict(**scope,verified=True,fromSeconds=pairs[0]['seconds'],
                throughSeconds=pairs[-1]['seconds'],minOffsetUs=lower,maxOffsetUs=upper)

def align1716(raw, authenticate):
    try:
        record=authenticate(raw)
    except Exception:
        return dict(issue='authentication',clock=None)
    out={}
    for kind in ('ampule','grenade'):
        try:
            out[kind]=dict(clock=produce(record,kind),issue=None)
        except (KeyError,TypeError,IndexError,AttributeError,ArithmeticError):
            out[kind]=dict(clock=None,issue='missing or malformed timing evidence')
        except ValueError as e:
            out[kind]=dict(clock=None,issue=str(e))
    return out
