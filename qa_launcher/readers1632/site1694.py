"""One passive Web Weaver Path site. Use Studio's authenticated lifetime binding."""
if __package__:
    from .site1691 import number,oid
else:
    from site1691 import number,oid
from copy import deepcopy
SCENE='kashyyyk_rryatt_trail'
AREA=SCENE+'_lvl_4'
MOB='ep3_slaver_blackscale_enforcer'
BASE='object/tangible/ground_spawning/area_spawner.iff'
SOURCE='kashyyyk/kash_blackscale_enforcer'
NAMES=tuple('rryatt_blackscale_enforcer_0'+str(i) for i in range(1,5))
RECTS=((-3908,1864,-2208,3114),(444,1880,2144,3130),(-3892,-1432,-2192,-182),
       (460,-1416,2160,-166),(-3924,-4872,-2224,-3622),(428,-4856,2128,-3606))
def area(x,z):
    if number(x) and number(z):
        return next((r for r in RECTS if r[0]<=x<=r[2] and r[1]<=z<=r[3]),None)

def resolve1694(record,verified):
    if verified(record) is not True or type(record) is not dict:
        return dict(ready=False,issues=['original'])
    q=deepcopy(record)
    issues=[]
    for k,v in dict(authoritative=True,scene=SCENE,mob=MOB,level=81,dead=False,denied=False,
                    story=False,area=SCENE,outside=True,template=BASE,spawner=True,tracked=True,
                    source=SOURCE,buildout=AREA,baseArea=SCENE,baseOutside=True,
                    active=True,configured=True).items():
        if type(q.get(k))!=type(v) or q[k]!=v:issues.append(k)
    for k in ('id','base'):
        if not oid(q.get(k)):issues.append(k)
    if q.get('id')==q.get('base'):issues.append('distinct')
    if q.get('name') not in NAMES:issues.append('name')
    for k in ('x','z','baseX','baseZ'):
        if not number(q.get(k)):issues.append(k)
    r=area(q.get('baseX'),q.get('baseZ'))
    if r is None or area(q.get('x'),q.get('z'))!=r:issues.append('campInstance')
    # Shared C1526 case pins effective 5%, independently of stock's wider valid range.
    if not number(q.get('chance')) or q['chance']!=5:issues.append('chance')
    return dict(ready=not issues,issues=issues,observed=q,regionHints=[r] if r else [])
