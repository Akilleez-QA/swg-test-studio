"""Commercial client coordinates are private. Expose only bounded comparisons."""
import math

def index(value):
    return type(value) is int and 0<=value<6

def number(value):
    return type(value) in (int,float) and abs(value)<100000 and math.isfinite(value)

def lane(x,z,yaw):
    if not all(map(number,(x,z,yaw))) or abs(math.remainder(yaw,360))>=.01:
        raise ValueError('bank-pose')
    selected=[i for i in range(6) if math.hypot(x+5434,z+2632.25+.25*i)<=.12]
    if len(selected)!=1:
        raise ValueError('bank-offset')
    return selected[0]

def project(data,reason,labels):
    if type(data) is not dict or set(data)!={'first','last','selected'}:
        raise ValueError('bank-schema')
    choice=data['selected']
    if choice is not None and not index(choice):
        raise ValueError('bank-choice')
    out={'selected':choice}
    for k in ('first','last'):
        row=data[k]
        if row is None:
            out[k]=None
            continue
        if type(row) is not dict or set(row)!=set('phase index reason x z radius body y valid wet rect dx dz sample top'.split()):
            raise ValueError('bank-fields')
        i=row['index']
        if not index(i) or row['reason'] not in labels or row['phase'] not in ('select','landed'):
            raise ValueError('bank-kind')
        if row['phase']=='landed' and i!=choice:
            raise ValueError('bank-arrival')
        if any(row[key] is not None and type(row[key]) is not bool for key in ('valid','wet','rect')):
            raise ValueError('bank-flag')
        for key in ('x','z','radius','body','y','dx','dz','sample','top'):
            if row[key] is not None and not number(row[key]):
                raise ValueError('bank-value')
        out[k]={field:value for field,value in row.items() if field not in ('x','z')}
    if not any(r and r['reason']==reason for r in (out['first'],out['last'])):
        raise ValueError('bank-cause')
    return out

EXPECTED={
 'area':'both nearby object and creature queries available',
 'interference':'no other player, unresolved, hostile, aggressive or fighting creature nearby',
 'landing':'dry nonswimming terrain with local and world pose within 0.12 m of measured ground',
 'unresolved':'every neighboring object local and initialized',
 'scene':'Corellia exterior with a valid world cell',
 'position':'horizontal distance from selected bank point at most 0.12 m',
 'radius':'nonnegative collision radius and finite body extent',
 'fit':'max(0.6 m, actual collision radius) strictly inside the dry margin',
 'height':'finite nonzero central terrain height',
 'invalid':'valid center location',
 'wet':'center above water',
 'rect':'no water under the body rectangle',
 'edge-height':'finite nonzero height at every edge sample',
 'slope':'absolute terrain height variation at most 0.25 m',
 'edge-invalid':'valid footprint samples',
 'edge-wet':'dry footprint samples',
 'water-height':'finite nonzero terrain height at water sample',
 'water-top':'finite water surface',
 'shallow':'water above terrain and ordinary fishable sample',
 'obstacle-data':'loaded finite obstacle geometry',
 'obstacle':'no blocking object inside the full cast corridor',
 'lane':'unobstructed water sample',
 'foot':'terrain hit within 0.12 m at dry center',
 'solid':'clear body collision volume',
 'column':'both stock column anchors present',
 'residency':'resident shore with resolved anchors',
 'selection':'retained bank index between 0 and 5',
 'repeat':'one selection before the only move',
 'index':'valid candidate index',
 'yaw':'absolute yaw error under 0.01 degrees'
}
LABELS={'617-'+name for name in EXPECTED}
