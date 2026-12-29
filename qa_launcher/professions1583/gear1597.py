"""Read-only W5 equipment family join. Caller authenticates W8/W9 creation and W4 snapshot."""
import re

def _id(v):
    return type(v) is str and re.fullmatch('[1-9][0-9]{0,18}',v) and 1<int(v)<2**63

def _match(a,b):
    return type(a) is type(b) and a==b

def _kind(path,row,mode,db):
    slots=row['slots']
    if path==db['defaultWeapon']:
        return mode=='default' and slots==['default_weapon'] and row['type']==6
    if any(part in path.split('/') for part in ('creature','vehicle','droid','turret','base')):
        return False
    if mode=='equipped':
        return slots in (['hold_r'],['hold_r','hold_l']) and 'atmospheric_missile_launcher' not in path
    return mode=='carried' and slots in ([],['hold_r'],['hold_r','hold_l'])

def verify(requested,observed,weapons):
    def answer(status,field=None,expected=True,actual=None):
        ok=status in ('verified','skipped')
        check=dict(component='equipment',field='equipment.'+(field or 'bound'),ok=ok,
                   requested=expected,observed=True if ok else actual,reason='gear-'+status)
        if actual=='absent':check.pop('observed')
        return dict(ok=ok,status=status,firstMissing=field,checks=[] if status=='skipped' else [check],
                    gearVerified=status=='verified' and mode in ('default','equipped'),effects=[])
    mode=requested.get('mode') if type(requested) is dict else None
    if requested is None:return answer('skipped')
    if mode not in ('empty','default','carried','equipped'):return answer('invalid','mode')
    r,o=requested,observed
    if type(o) is not dict:return answer('missing','snapshot')
    def fail(k,expected=True):
        v=o.get(k)
        actual='absent' if k not in o else None if v is None else v if type(v) is bool or (
            type(v) is int and (v==0 or k in ('species','gender','race','weaponType'))) else 'different'
        return answer('missing',{'actor':'subject','parent':'container','slotItem':'position'}.get(k,k),expected,actual)
    try:
        for k in ('ordinary','player','creationVerified'):
            if o.get(k) is not True:return fail(k)
        if not _id(o.get('actor')):return fail('actor')
        if o.get('subject')!=o['actor']:return fail('subject')
        if not _match(r.get('playerTemplate'),o.get('playerTemplate')) or not re.fullmatch(
            'object/creature/player/[a-z_]+_(male|female)[.]iff',r['playerTemplate']):return fail('playerTemplate')
        for k in ('species','gender','race'):
            if type(r.get(k)) is not int or r[k]<0 or not _match(r[k],o.get(k)):return fail(k,r.get(k))
        if not isinstance(r.get('skillTemplate'),str) or not r['skillTemplate'] or o.get('skillTemplate')!=r['skillTemplate']:
            return fail('skillTemplate')
        for k in ('right','left','currentWeapon','defaultWeapon'):
            if o.get(k)!='0' and not _id(o.get(k)):return fail(k)
            if o[k]==o['actor']:return fail(k)
        if mode=='empty':
            if any(r.get(k) is not None for k in ('weaponType','template','slot')):return answer('invalid','empty')
            for k in ('right','left'):
                if o[k]!='0':return fail(k,'empty')
            if o['currentWeapon']!='0' and not (o['currentWeapon']==o['defaultWeapon'] and
               o.get('defaultFlag') is True and o.get('template')==weapons['defaultWeapon']
               and _match(o.get('weaponType'),6) and o.get('parent')==o['actor']):return fail('currentWeapon')
            return answer('verified')
        t=r.get('weaponType')
        if type(t) is not int or not 0<=t<=13 or not _match(weapons['types'][str(t)]['id'],t):
            return answer('invalid','weaponType')
        path=r['template']
        source=weapons['templates'].get(path)
        if not source or not _match(source['type'],t) or not _kind(path,source,mode,weapons):
            return answer('invalid','source')
        if o.get('template')!=path:return fail('template',path)
        if not _match(o.get('weaponType'),t):return fail('weaponType',t)
        if not _id(o.get('item')) or o['item']==o['actor'] or o['item']!=o.get('boundItem'):return fail('item')
        item=o['item']
        if mode=='carried':
            if not _id(o.get('bag')) or o['bag'] in (item,o['actor']) or o.get('bagOwner')!=o['actor']:return fail('bag')
            if o.get('parent')!=o['bag']:return fail('parent')
            if any(item==o[k] for k in ('currentWeapon','defaultWeapon','right','left')):return fail('carried')
            if 'certified' in r and r['certified'] is not True:return answer('invalid','certified')
            if r.get('certified') and o.get('certified') is not True:return fail('certified')
            return answer('verified')
        slots=source['slots']
        if r.get('slot')!=slots[0] or o.get('slot')!=slots[0]:return fail('slot',slots[0])
        if o.get('parent')!=o['actor']:return fail('parent')
        for k in ('slotItem','currentWeapon'):
            if o.get(k)!=item:return fail(k)
        if o.get('defaultFlag') is not (mode=='default') or (o['defaultWeapon']==item)!=(mode=='default'):
            return fail('defaultWeapon')
        for k,name in [('right','hold_r'),('left','hold_l')]:
            if o[k]!=(item if name in slots else '0'):return fail(k,'same-item' if name in slots else 'empty')
        if o.get('atmospheric') is not False:return fail('atmospheric',False)
        if o.get('certified') is not True:return fail('certified')
        if t in (9,10,11) and not o['skillTemplate'].startswith('force'):return fail('skillTemplate','force')
        return answer('verified')
    except (KeyError,ValueError,TypeError,AttributeError,IndexError):
        return answer('invalid','catalog')

def fixture(weapons,raw_type,mode='equipped'):
    """Offline only. Synthetic custodian, no grant or ticket identity."""
    t=raw_type
    r=dict(mode=mode,playerTemplate='object/creature/player/human_male.iff',species=0,gender=0,race=0,
           skillTemplate='force_sensitive_1a' if t in (9,10,11) else 'medic_1a')
    o=dict(r,ordinary=True,player=True,creationVerified=True,actor='101',subject='101',right='0',left='0',
           defaultWeapon='102',currentWeapon='102',defaultFlag=True,template=weapons['defaultWeapon'],
           parent='101',weaponType=6)
    if mode=='empty' and t is None:return r,o
    if type(t) is not int:raise ValueError('unsupported type')
    for path,row in weapons['templates'].items():
        if row['type']==t and _kind(path,row,mode,weapons):break
    else:raise ValueError('no supported source row')
    item='102' if mode=='default' else '103'
    r.update(template=path,weaponType=t)
    o.update(template=path,weaponType=t,item=item,boundItem=item,certified=True,atmospheric=False)
    if mode=='carried':
        o.update(parent='104',bag='104',bagOwner='101')
    else:
        r.update(slot=row['slots'][0])
        o.update(slot=r['slot'],slotItem=item,currentWeapon=item,defaultFlag=mode=='default')
        if mode=='equipped':
            o.update(right=item,left=item if 'hold_l' in row['slots'] else '0')
    return r,o

def resolve(requested,weapons,players):
    """Trusted Studio compiler only. This resolves a condition, never selects an item to grant."""
    mode=requested['mode']
    char=players['players'][requested['playerTemplate']]
    for key,field in [('species','speciesCode'),('race','raceCode'),('gender','genderCode')]:
        if not _match(requested[key],char[field]):raise ValueError('gear-character')
    if mode=='empty':
        if any(requested.get(k) is not None for k in ('weaponType','slot','template','certified')):
            raise ValueError('gear-empty-request')
        return (mode,None,-1,None,False)
    path=requested['template']
    row=weapons['templates'][path]
    t=requested['weaponType']
    if (type(t) is not int or not 0<=t<14 or not _match(t,row['type']) or not _kind(path,row,mode,weapons)
        or requested.get('slot')!=(None if mode=='carried' else row['slots'][0])):
        raise ValueError('gear-source')
    if 'certified' in requested and requested['certified'] is not True:raise ValueError('gear-cert')
    return mode,path,t,({('hold_r',):'hold_r',('hold_r','hold_l'):'hold_both',
          ('default_weapon',):'default_weapon'}[tuple(row['slots'])] if mode!='carried' else None),mode!='carried' or requested.get('certified',False)

def _restriction(r,o,c):
    if r['mode'] in ('empty','default') or (r['mode']=='carried' and 'certified' not in r):return None
    if o.get('kind') not in ('dynamic','static','other'):return 'kind'
    if type(o.get('level')) is not int or o['level']<1:return 'level'
    if type(o.get('speciesRequired')) is not int or o['speciesRequired'] not in (-1,o['species']):return 'speciesRequired'
    for f in ('rebel','imperial'):
        if type(o.get(f+'Only')) is not bool or o[f+'Only'] and o.get(f) is not True:return f+'Only'
    if o['skillTemplate'].startswith('force'):
        if o.get('forceRun') is not False:return 'forceRun'
        if r['weaponType'] in (9,10,11) and (o.get('color') is not True or o.get('crystals') is not True):
            return 'crystals'
    level,skill=o.get('requiredLevel'),o.get('requiredSkill')
    if type(level) is not int or level< -1 or level>o['level']:return 'requiredLevel'
    if type(skill) is not str or not o['skillTemplate'].startswith(skill):return 'requiredSkill'
    if o['kind']=='static':
        record=c['master'].get(o.get('staticKey'))
        if (not record or record['template']!=r['template'] or record['required_level']!=level or
                (record['required_skill'] or '')!=skill):return 'staticKey'
    elif o['kind']=='dynamic':
        if level<0 or skill:return 'dynamic'
    elif type(o.get('core')) is not bool:return 'core'
    # The retained TAB is not a measured runtime IFF. Disagreement requires reconciliation.
    for record in c['weaponLevelSource'].get(r['template'],()):
        if record['species_restriction']!=o['speciesRequired']:return 'speciesSource'
        if o['kind']=='other':
            if (record['secondary_restriction'] or '')!=skill:return 'classSource'
            if not o['core'] and record['weapon_level'] not in (None,level):return 'levelSource'
    return None

def verify_snapshot(requested,receipt,weapons,players,certificates,*,authenticate,_delivery=False):
    """One authenticated W4 after sample and optional bound facts from p1597GearFacts.
    authenticate must verify the same subject and item lives, approved plan, W8 choice,
    entitlement, W5 catalog pins and the ordinary lease before exposing this snapshot.
    """
    def hold(k):
        return dict(ok=False,status='missing',firstMissing=k,gearVerified=False,effects=[],
            checks=[dict(component='equipment',field='equipment.'+k,ok=False,requested=True,observed=None,reason='gear-'+k)])
    if requested is None:return verify(None,None,weapons)
    stage='binding'
    try:
        if authenticate(requested,receipt,weapons,players,certificates) is not True:return hold(stage)
        if weapons['build']!=certificates['build']:return hold('catalog')
        stage='source'
        mode,path,t,arr,cert=resolve(requested,weapons,players)
        stage='snapshot'
        root=receipt['profession1583']
        context=root['context']['after']
        a,b=context['character'],context['combat']
        if (_delivery or 'player' in a) and a.get('player') is not True:return hold('player')
        if (_delivery or 'inCombat' in b) and b.get('inCombat') is not False:return hold('combatState')
        o=dict(actor=receipt['actor'],subject=receipt['actor'],ordinary=True,player=True,creationVerified=True,
               skillTemplate=root['template'],playerTemplate=a['template'],level=a['level'],species=a['species'],
               gender=a['gender'],race=a['race'],right=b['hold_r'],left=b['hold_l'],
               currentWeapon=b['currentWeapon'],defaultWeapon=b['defaultWeapon'])
        if mode!='empty':
            stage='boundItem'
            f=root['gear1597']
            if f['subject']!=o['actor']:return hold('subject')
            for k in ('boundItem','template','weaponType','parent','atmospheric','certified'):
                o[k]=f[k]
            o['item']=b['defaultWeapon'] if mode=='default' else b['currentWeapon'] if mode=='equipped' else receipt['weapon']
            if 'weapon' in receipt and receipt['weapon']!=o['item']:return hold('boundItem')
            if mode=='carried':
                if f['bag']!=b['bag'] or f['bagOwner']!=b['bagOwner']:return hold('bag')
                o.update(bag=f['bag'],bagOwner=f['bagOwner'])
            else:
                stage='slot'
                row,=[v for v in root['equipment']['after'] if v and v['slot']==requested['slot']]
                for k,want in [('actor',o['actor']),('item',o['item']),('template',o['template']),
                               ('parent',o['parent']),('certified',o['certified']),('currentWeapon',o['currentWeapon'])]:
                    if not _match(row[k],want):return hold('slotBinding')
                if (_delivery or 'weapon' in row) and row.get('weapon')!=b['weapon']:return hold('weaponFacts')
                o.update(slot=row['slot'],slotItem=row['slotItem'])
            if cert and mode!='default':
                stage='restrictions'
                for k in ('kind','speciesRequired','rebelOnly','imperialOnly','rebel','imperial','color',
                          'crystals','forceRun','requiredLevel','requiredSkill','staticKey','core'):
                    o[k]=f.get(k)
                problem=_restriction(requested,o,certificates)
                if problem:return hold(problem)
        if mode!='carried':
            stage='currentWeapon'
            w=b['weapon']
            if mode=='empty' and o['currentWeapon']=='0' and w is None:pass
            else:
                if w['id']!=o['currentWeapon']:return hold(stage)
                if 'weaponValid' in w or 'player' in a:
                    if w['weaponValid'] is not True:return hold('weaponValid')
                    if w['atmospheric'] is not False:return hold('atmospheric')
                if mode!='empty' and (w['template']!=path or not _match(w['type'],t) or w['parent']!=o['parent']):
                    return hold('currentBinding')
                o.update(defaultFlag=w['defaultFlag'],template=w['template'],weaponType=w['type'],parent=w['parent'])
        return verify(requested,o,weapons)
    except (KeyError,TypeError,IndexError,AttributeError,ValueError):
        return hold(stage)

def verify_delivery(requested,receipt,weapons,players,certificates,*,authenticate):
    """U1602 consumer. Reject legacy fixtures lacking current measured fields."""
    return verify_snapshot(requested,receipt,weapons,players,certificates,
                           authenticate=authenticate,_delivery=True)
