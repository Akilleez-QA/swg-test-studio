"""Pure comparison of requested gear against one authenticated pre-action snapshot.
The caller binds the receipt to the current attempt, build, player and item lives.
No profession key implies equipment. No item implies a modifier or gameplay effect.
"""
import re

_ABSENT = object()

def _id(value):
    return (type(value) is str and re.fullmatch('[1-9][0-9]{0,18}', value)
            and 1 < int(value) < 2**63)

def _slot(value):
    return type(value) is str and re.fullmatch('[a-zA-Z][a-zA-Z0-9_]{0,95}', value)

def _template(value):
    return (type(value) is str and len(value) <= 192 and
            re.fullmatch(r'object/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.iff', value))

def _observed(value, valid):
    if value is _ABSENT:
        return 'absent'
    if value is None:
        return None
    if type(value) is int and value == 0:
        return 0
    if value == '0':
        return 'empty'
    return 'different' if valid(value) else 'invalid'

def verify_component(requested, observed, catalog_entry):
    """Use component lists or verify_path for full profession1583 maps.
    catalog_entry is deliberately unused. W8 owns path matching.
    """
    checked = 0
    def result(status, field=None, expected=None, actual=None):
        checks=[]
        if checked:
            checks.append(dict(component='equipment',field='equipment.verifiedSlots',
                               ok=True,requested=checked,observed=checked,reason='equipped'))
        if field is not None:
            for private,public in [('.actor','.subjectMatch'),('.item','.boundItem'),
                                    ('.parent','.directlyEquipped'),('.slotItem','.slotMatch')]:
                if field.endswith(private):
                    field=field[:-len(private)]+public
                    break
            check=dict(component='equipment',field=field,ok=False,reason='equipment-'+status,
                       requested=expected.replace(' ','-') if type(expected) is str else expected)
            if actual!='absent':
                check['observed']=actual
            checks.append(check)
        return dict(checks=checks,status=status, ok=status in ('skipped','verified'),
                    requested=status!='skipped', checked=checked, firstMissing=field,
                    expected=expected, actual=actual,
                    missing=[] if field is None else [dict(field=field,expected=expected,actual=actual)],
                    effects=[])
    if requested is None or type(requested) is list and not requested:
        return result('skipped')
    if type(requested) is not list:
        return result('invalid','equipment','ordered list','invalid')
    # Validate all requested keys before accepting a checked prefix.
    slots=set()
    for i,req in enumerate(requested):
        path=f'equipment[{i}]'
        if type(req) is not dict or set(req)-{'slot','template','certified','current'}:
            return result('invalid',path,'equipment prerequisites only','invalid')
        slot=req.get('slot')
        if not _slot(slot) or slot in slots:
            return result('invalid',path+'.slot','unique slot','duplicate' if _slot(slot) else 'invalid')
        slots.add(slot)
        if not _template(req.get('template')):
            return result('invalid',path+'.template','exact server object IFF','invalid')
        for k in ('certified','current'):
            if k in req and req[k] is not True:
                return result('invalid',path+'.'+k,'true or omitted','invalid')
    if type(observed) is not dict:
        return result('missing','equipment','bound observations',None if observed is None else 'invalid')
    actor=observed.get('actor',_ABSENT)
    if not _id(actor):
        return result('missing','equipment.actor','bound actor',_observed(actor,_id))
    rows=observed.get('slots',_ABSENT)
    if type(rows) is not list:
        return result('missing','equipment.slots','slot observations',_observed(rows,lambda v:False))
    for i,req in enumerate(requested):
        path=f'equipment[{i}]'
        matches=[row for row in rows if type(row) is dict and row.get('slot')==req['slot']]
        if len(matches)!=1:
            return result('missing',path+'.slot',req['slot'],'ambiguous' if matches else None if any(r is None for r in rows) else 'absent')
        row=matches[0]
        item=row.get('item',_ABSENT)
        for key,want in [('actor',actor),('item',None),('parent',actor),('slotItem',item)]:
            v=row.get(key,_ABSENT)
            if not _id(v) or (v==actor if key=='item' else v!=want):
                label='same actor' if key in ('actor','parent') else 'distinct bound item' if key=='item' else 'same item'
                return result('missing',path+'.'+key,label,_observed(v,_id))
        v=row.get('template',_ABSENT)
        if not _template(v) or v!=req['template']:
            return result('missing',path+'.template',req['template'],v if _template(v) else _observed(v,_template))
        if req.get('certified'):
            v=row.get('certified',_ABSENT)
            if v is not True:
                return result('missing',path+'.certified',True,False if v is False else _observed(v,lambda v:False))
        if req.get('current'):
            v=row.get('currentWeapon',_ABSENT)
            if not _id(v) or v!=item:
                return result('missing',path+'.currentWeapon','same item',_observed(v,_id))
        checked+=1
    return result('verified')

def verify_path(requested,observed,catalog_entry):
    """Studio injects verified outer receipt actor into observed.actor privately."""
    if type(requested) is not dict:
        return verify_component(requested,observed,catalog_entry)
    if 'equipment' not in requested and any(k in requested for k in ('slot','certified','current')):
        return verify_component(False,None,catalog_entry)
    wanted=requested.get('equipment')
    if wanted is None or type(wanted) is list and not wanted:
        return verify_component(wanted,None,catalog_entry)
    value={} if type(observed) is not dict else observed
    snapshot=value.get('equipment',_ABSENT)
    if type(snapshot) is dict:
        after=snapshot.get('after',_ABSENT)
    elif snapshot is None or snapshot is _ABSENT:
        after=snapshot
    else:
        after=False
    return verify_component(wanted,dict(actor=value.get('actor',_ABSENT),slots=after),catalog_entry)

verify = verify_path
