"""P14-919. Host authenticates each cut. Only the scoped transfer can move."""
from copy import deepcopy
from math import dist, isfinite
from re import fullmatch, ASCII
if __package__:
    from .talus1701 import markers
else:
    from talus1701 import markers

POINT = [-2218, 20, 2319]
PAD = [-2211.76, 20, 2301.514]
STAR = '4965638'
def number(x):
    return type(x) in (float, int) and isfinite(x)
def vector(v):
    return type(v) is list and len(v)==3 and all(map(number,v))
def tag(x):
    return type(x) is str and bool(fullmatch(r'[\w.-]{1,128}',x,ASCII))
def pin(x):
    return type(x) is str and bool(fullmatch('[0-9a-f]{64}',x))

class Hold(Exception):
    pass

def setup919(io):
    """One synchronous host operation. No fallback, polling or reload."""
    r = dict(stage='binding', issue=None, attempted=False, binding=None, evidence={})
    def check(field,want,got):
        if type(want)!=type(got) or want!=got:
            r['issue']=dict(stage=r['stage'],field=field,expected=want,actual=got)
            raise Hold()
    def yes(frame,*keys):
        for k in keys:
            check(k,True,frame.get(k))
    try:
        b, data = deepcopy(io.verified())
        check('ticket','919',b.get('ticket'))
        for k in ('attempt','generation','build','session','life'):
            check(k,True,tag(b.get(k)))
        check('registrySha256',True,pin(b.get('registrySha256')))
        check('observer',True,type(b.get('observer')) is str and
              bool(fullmatch('[1-9][0-9]{0,18}',b['observer'])) and
              1<int(b['observer'])<2**63 and b['observer']!=STAR)
        check('registry issues',{},data.get('issues'))
        check('markers',markers(data['sceneIndex'],data['areaIndex']),data.get('markers'))
        check('roster',['stormtrooper']*11+['imperial_private','imperial_corporal'],data.get('roster'))
        yes(b,'effectiveGuardSpawner','effectiveGuardWander','effectiveWaypoints','effectiveEgg','effectiveRegion')
        handoff={k:b[k] for k in ('attempt','build','observer','registrySha256')}
        handoff['markers']=data['markers']
        previous=-1
        def cut(stage,read,scene):
            nonlocal previous
            r['stage']=stage
            f=deepcopy(read())
            r['evidence'][stage]=f
            check('scope',b,f.get('scope'))
            check('scene',scene,f.get('scene'))
            yes(f,'current','authoritative','complete')
            check('ordered',True,type(f.get('ordinal')) is int and f['ordinal']>previous)
            previous=f['ordinal']
            check('ms',True,type(f.get('ms')) is int and f['ms']>0)
            return f
        def actor(f,point):
            yes(f,'ordinary','freshDisposable','exclusive','neutral','active','upright',
                'stationary','solo','dry','clear','unattached','unprivileged','peaceful')
            check('parent','0',f.get('parent'))
            check('radius',True,number(f.get('radius')) and f['radius']>=0)
            check('world pose',True,vector(f.get('world')))
            for k in ('local','world','peer'):
                v=f.get(k)
                if not vector(v) or dist(v,point)>.12 or dist(v,f['world'])>.12:
                    check(k,point,v)
        def site(f):
            check('starport',STAR,f.get('starport'))
            check('template','object/building/military/outpost_starport.iff',f.get('template'))
            check('pad',True,vector(f.get('pad')) and dist(f['pad'],PAD)<.01)
            check('padLife',True,tag(f.get('padLife')))
            yes(f,'resident','exterior','dry','walkable','nativeClear','occupancyClear','padFloorVerified','padColumnClear')
            q=f.get('point')
            if not vector(q) or q[::2]!=POINT[::2] or abs(q[1]-20)>.12:
                check('footing',POINT,q)
        origin=cut('origin',io.birth,'tatooine')
        check('birth',True,vector(origin.get('world')))
        actor(origin,origin['world'])
        check('request',True,pin(origin.get('request')))
        target=cut('preflight',lambda:io.talus(deepcopy(origin),POINT.copy()),'talus')
        check('request',origin['request'],target.get('request'))
        site(target)
        check('probe',True,pin(target.get('probe')))
        check('body',origin['radius'],target.get('radius'))
        for key in ('sphere07','sphere13'):
            check(key,False,target.get(key))
        ready=cut('departure',io.recheck,'tatooine')
        actor(ready,origin['world'])
        check('radius',origin['radius'],ready['radius'])
        check('probe',target['probe'],ready.get('probe'))
        age=ready['ms']-target['ms']
        if not origin['ms']<=target['ms'] or not 0<=age<=2000:
            check('preflight age ms','ordered, 0..2000',age)
        r['stage']='transfer'
        check('spent once',True,io.spend(deepcopy(b),target['probe']))
        r['attempted']=True
        landing=cut('landing',lambda:io.transfer(deepcopy(target)),'talus')
        check('probe',target['probe'],landing.get('probe'))
        yes(landing,'arrivalHook','sceneReady','selfApplied')
        check('syncOnly',False,landing.get('syncOnly'))
        age=landing['ms']-target['ms']
        if landing['ms']<ready['ms'] or age>30000:
            check('landing age ms','ordered, <=30000',age)
        site(landing)
        check('padLife',target['padLife'],landing['padLife'])
        check('radius',origin['radius'],landing['radius'])
        actor(landing,target['point'])
        actor(landing,landing['point'])
        r.update(stage='arrived',binding=handoff)
    except Hold:
        pass
    except Exception as exc:
        r['issue']=dict(stage=r['stage'],field='provider',expected='verified receipt',actual=type(exc).__name__)
    return r
