"""Private per-craft join. Studio authenticates selection, sequence, settlement,
station continuity and stock evidence. No craft commands or material creation."""
from collections import Counter
from copy import deepcopy
if __package__:
    from .product1643 import RECIPES, oid
else:
    from product1643 import RECIPES, oid

# P12-822 / P13-638 ordered resource-class requirements, never observations.
SLOTS = {
    929: ('wood',150,'steel',30),
    950: ('metal',100,'hide_leathery_yavin4',35),
    951: ('metal',100,'hide_leathery_yavin4',35),
    952: ('metal',100,'hide_bristley_yavin4',15),
    953: ('metal',100,'hide_bristley_yavin4',15),
    954: ('metal',600,'ore_extrusive',300),
    955: ('metal',150,'hide_leathery_yavin4',50),
    956: ('iron',250,'iron',250), 957: ('iron',450,'iron',450),
    958: ('metal_nonferrous',100,'aluminum',75),
    959: ('metal_nonferrous',250,'aluminum',250),
}


def project1646(record, authenticate):
    data=deepcopy(authenticate(record))
    def need(ok,field):
        if not ok:
            raise ValueError('custody1646-'+field)
    job=data['job']
    ids=[job[k] for k in ('actor','bag','tool','schematic')]
    need(job['tester']=='W5' and job['recipe']=='structures822' and all(map(oid,ids))
         and len(set(ids))==4 and type(job['draft']) is int and job['draft'] in RECIPES,'binding')
    row=RECIPES[job['draft']][0]
    names=('tapestry_wood','tapestry_support') if row==929 else ('frame','seat' if row<956 else 'table_top')
    requirements=SLOTS[row]
    prior=-1
    at=job['opened_ms']
    product=None
    frames={}
    stocks=[]
    for phase in ('original','loaded','crafted'):
        event=data[phase]
        f=event['custody']
        seq=event['sequence']
        need(event['binding']==job and f['phase']==phase and f['complete'] is True and
             all(f[k]==job[k] for k in ('actor','bag','tool','schematic','draft')),phase+'-binding')
        need(type(seq) is int and seq>prior and type(f['observed_ms']) is int
             and at<=f['observed_ms']<job['expires_ms'],phase+'-order')
        prior,at=seq,f['observed_ms']
        final=phase=='crafted'
        if product is None:
            product=f['preview']
            need(oid(product) and product not in ids,'preview')
        need(f['product' if final else 'preview']==product,phase+'-identity')
        rows=f['rows']
        need(type(rows) is list and 1<=len(rows)<=4096 and len({x['id'] for x in rows})==len(rows)
             and all(oid(x['id']) and x['id'] not in ids and oid(x['parent']) and
                     type(x['template']) is str and x['template'] for x in rows),phase+'-rows')
        found=[x for x in rows if x['id']==product]
        need(len(found)==1 and found[0]['parent']==job['bag' if final else 'tool']
             and 'type' not in found[0],phase+'-edge')
        crates={}
        for x in rows:
            if x['id']==product:
                continue
            need(oid(x['type']) and type(x['count']) is int and x['count']>0 and
                 type(x['classes']) is list,phase+'-crate')
            crates[x['id']]=x
        stocks.append(crates)
        if not final:
            need(type(event['craftingStage']) is int and event['craftingStage']==2,phase+'-stage')
            need(len(f['slots'])==2,phase+'-slots')
            for i,s in enumerate(f['slots']):
                need(type(s['index']) is int and s['index']==i and s['name']==names[i],phase+'-slot-name')
                if phase=='original':
                    need('type' not in s and 'count' not in s,'preloaded')
                else:
                    need(oid(s['type']) and type(s['count']) is int and s['count']>0,'loaded-count')
        frames[phase]=dict(f,binding=job,sequence=seq)
    original,loaded,crafted=stocks
    need(loaded==crafted,'resource-return-or-drift')
    need(loaded.keys()<=original.keys(),'new-crate')
    debits=Counter()
    for key,x in original.items():
        y=loaded.get(key)
        remaining=0 if y is None else y['count']
        need(y is None or all(y[k]==v for k,v in x.items() if k!='count'),'crate-drift')
        need(remaining<=x['count'],'crate-increase')
        if remaining!=x['count']:
            need(x['parent']==job['bag'],'indirect-material')
            debits[x['type']]+=x['count']-remaining
    used=Counter()
    for i,s in enumerate(frames['loaded']['slots']):
        kind,count=requirements[2*i:2*i+2]
        source=[x for x in original.values() if x['type']==s['type']]
        need(source and all(kind in x['classes'] for x in source) and s['count']==count,'slot-'+str(i))
        used[s['type']]+=s['count']
    need(used==debits,'material-delta')
    facts=data['facts']
    final=frames['crafted']
    need(facts['product']==product and facts['issue1646'] is None and
         found[0]['template']==facts['template'],'product-facts')
    found[0].update({k:facts[k] for k in ('maxHitpoints','item_quality')})
    final['xp']=facts['xp']
    for k in ('success','settled','realPrototype'):
        need(data['crafted'][k] is True,'delivery-'+k)
        final[k]=data['crafted'][k]
    for k in ('resolved','rendered'):
        final[k]=data['crafted'].get(k)
    return dict(job=job,**frames,debits=dict(debits))
