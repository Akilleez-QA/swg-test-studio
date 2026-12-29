"""Read-only GU-20.0-072/073/074 and GU-20.1-009/010 data identities."""
from talus1701 import sha,table,need

SKILLS='datatables/skill/skills.iff'
EXPERTISE='datatables/expertise/expertise.iff'
NORMAL={SKILLS:'c43f37ce88e73c77afc4a287024dbe177ae102d09e9f12d552732c12d752c6ae',
        EXPERTISE:'e7fef051f701488966122f10ba09671845f93903257e5ad75165e7928f47feec'}
PREFIX='expertise_me_'
BOXES=[PREFIX+s+'_1' for s in ('enhance_strength','enhance_agility','enhance_precision',
                              'evasion','enhance_block','enhance_dodge')]
BOXES += [PREFIX+s+'_'+str(i) for s in ('energy_armor','kinetic_armor') for i in range(1,5)]
CHAIN=['class_medic_phase1_'+s for s in ('novice','02','03','04')]
COMMAND='me_drag_1'

def unpack(data,path):
    names,types,rows=table(data)
    need(len(set(names))==len(names) and names[0]=='NAME',path+' columns')
    result={}
    for row in rows:
        key=row[0]
        if not key:continue
        norm=key.strip().lower()
        if norm in BOXES+CHAIN+[PREFIX+'drag']:
            need(key==norm and key not in result,path+' ambiguous '+norm)
        result.setdefault(key,dict(zip(names,row)))
    need(PREFIX+'drag' not in result,path+' obsolete Drag expertise')
    return (names,types),result,rows

def project(decoded):
    (_,skills,srows),(_,tree,erows)=decoded[SKILLS],decoded[EXPERTISE]
    fields={}
    for name in BOXES:
        need(name in skills and name in tree,'missing '+name)
        s,e=skills[name],tree[name]
        coord=tuple(e[k] for k in ('TREE','TIER','GRID','RANK'))
        need(sum(tuple(row[1:5])==coord for row in erows)==1,'coordinate collision '+name)
        fields[name]={**e,**{k:s[k] for k in ('PARENT','SKILLS_REQUIRED','SKILLS_REQUIRED_COUNT','PRECLUSION_SKILLS','COMMANDS')}}
    commands=decoded[SKILLS][0][0].index('COMMANDS')
    owners=[(row[0],c.strip()) for row in srows for c in row[commands].split(',') if c.strip().lower()==COMMAND]
    need(owners==[(CHAIN[-1],COMMAND)],'me_drag_1 owners '+repr(owners))
    chain={}
    total=0
    for name in CHAIN:
        need(name in skills,'missing '+name)
        s=skills[name]
        total+=s['XP_COST']
        chain[name]={k:s[k] for k in ('PARENT','SKILLS_REQUIRED','SKILLS_REQUIRED_COUNT','XP_COST','XP_TYPE','POINTS_REQUIRED')}
        chain[name]['cumulativeXP']=total
    return {'405':fields,'409':{'command':COMMAND,'grant':owners[0][0],'chain':chain,'dragExpertise':False}}

def match1721(reference, supplied, approved):
    """Pairs keyed by logical path. Approval must independently bind each origin and digest."""
    baseline={}
    for path,digest in NORMAL.items():
        b=reference.get(path)
        need(type(b) is bytes and sha(b)==digest,'A402/A414 reference '+path)
        baseline[path]=unpack(b,path)
    expected=project(baseline)
    result={}
    for side in ('client','server'):
        group=supplied.get(side)
        pins=approved.get(side)
        need(type(group) is dict and type(pins) is dict,side+' pair')
        decoded={}
        provenance={}
        for path in NORMAL:
            label=side+' '+path
            item=group.get(path)
            pin=pins.get(path)
            need(type(item) is dict and type(pin) is dict,label+' input')
            origin=item.get('origin')
            need(type(origin) is str and origin.strip() and origin==pin.get('origin'),label+' origin')
            data=item.get('data')
            need(type(data) is bytes,label+' bytes')
            digest=sha(data)
            need(digest==pin.get('sha256'),label+' digest '+digest)
            provenance[path]={'origin':origin,'sha256':digest}
            decoded[path]=baseline[path] if digest==NORMAL[path] else unpack(data,label)
            need(decoded[path][0]==baseline[path][0],label+' schema')
        try:actual=project(decoded)
        except ValueError as err:raise ValueError(side+' '+str(err)) from err
        for ticket,values in expected.items():
            for key,value in values.items():
                got=actual[ticket][key]
                if got!=value:
                    if isinstance(value,dict):
                        for field,v in value.items():
                            need(got[field]==v,f'{side} {ticket} {key}.{field} expected {v!r} actual {got[field]!r}')
                    raise ValueError(f'{side} {ticket} {key} mismatch')
        result[side]=provenance
    return {'identities':expected,'provenance':result,'effective':None}
