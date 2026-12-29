"""Private offline Medic road source, no operator or assignment."""
from hashlib import sha256
import json
import re
if __package__:
    from . import plan1607,road1605
else:
    import plan1607,road1605

def need(ok, reason):
    if not ok:
        raise ValueError('drag1721-'+reason)

def compose(shared,compiled,curve,starter,characters,player,*,tester,recipe,template):
    need(type(tester) is str and re.fullmatch('W[1-9][0-9]?',tester) and recipe=='drag409','scope')
    inputs=road1605._inputs(shared,compiled)
    plans=[]
    key='medic_1a'
    for level,n in ((9,3),(10,4)):
        request=dict(template=key,profession='medic',creation='science_medic',
                     progression={key:dict(level=level,rank=n,xpType='combat_general')})
        p=plan1607.resolve(shared,compiled,curve,starter,characters,request,player)
        args,fields=road1605._resolve(inputs,request)
        need(args==p['road'] and p['training'] is None and p['entry']['strClassName']=='medic'
             and p['setup']['starter1591']==[key,'science_medic','class_medic_phase1_novice']
             and fields[5::3]==args[1] and len(args[1])==24,'road')
        plans.append((p,fields))
    (before,first),(after,last)=plans
    path=first[5::3]
    costs=first[6::3][:4]
    low,high=first[4],last[4]
    need(before['setup']==after['setup'] and first[5:]==last[5:] and
         path[3]=='class_medic_phase1_04' and sum(costs[:3])<low<high==sum(costs)
         and all(0<c<=cap for c,cap in zip(costs[1:],first[7::3][:3])),'threshold')
    need(type(template) is bytes and sha256(template).hexdigest()=='7756cf11ec3ea9cf16ea362d775dd3e7df93e8ae7f0e04a657b48fe18cb3062d','private-template')
    text=template.decode('utf8')
    for marker,value in [('ROLE',json.dumps(tester)),('PLAYER',json.dumps(player)),
                         ('PATH',','.join(map(json.dumps,path))),('COSTS',','.join(map(str,costs))),
                         ('LOW',str(low)),('HIGH',str(high))]:
        need(text.count('@'+marker+'@')==1,'anchor')
        text=text.replace('@'+marker+'@',value)
    return before,after,text
