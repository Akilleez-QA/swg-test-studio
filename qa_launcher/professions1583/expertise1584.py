"""Offline, pure projection. The caller authenticates actor, attempt, source and template."""
from re import fullmatch

def _key(v):
    return type(v) is str and fullmatch(r'[A-Za-z0-9_./-]{1,128}',v) is not None

def _keys(v):
    return type(v) is list and all(map(_key,v)) and len(v)==len(set(v))

def _nat(v):
    return type(v) is int and 0<=v<=2147483647

def _result(status,missing=None,expected=None,actual=None,checked=(),effects=None):
    return dict(status=status,ok=status in ('skipped','verified'),requested=status!='skipped',
                firstMissing=missing,expected=expected,actual=actual,checked=list(checked),
                effects={} if effects is None else effects)

def verify(requested,observed,catalog_entry):
    if type(requested) is not dict:
        return _result('invalid','request')
    if requested.get('expertise') in (None,[],{}):
        return _result('skipped')
    if requested.get('template') is not None and (type(catalog_entry) is not dict or requested['template']!=catalog_entry.get('templateName')):
        return _result('invalid','catalog.templateName')
    return component(requested['expertise'],observed.get('expertise') if type(observed) is dict else None,catalog_entry)

def component(requested,observed,catalog_entry):
    if requested is None or requested==[]:
        return _result('skipped')
    if type(requested) is list:
        requested={'trained':requested}
    if type(requested) is not dict or set(requested)-{'trained','abilities','ledger'}:
        return _result('invalid','expertise.request')
    ranks=requested.get('trained',[])
    abilities=requested.get('abilities',[])
    points=requested.get('ledger',{})
    names=('earned','allocated','free')
    if not _keys(ranks) or not _keys(abilities) or type(points) is not dict or set(points)-set(names) or not all(map(_nat,points.values())):
        return _result('invalid','expertise.request.fields')
    if not ranks and not points and not abilities:
        return _result('skipped')
    if abilities and not ranks:
        return _result('invalid','expertise.ability-origin')
    table=catalog_entry if type(catalog_entry) is dict else {}
    trees,rows=table.get('expertiseTrees'),table.get('expertiseByName')
    if type(trees) in (list,tuple) and all(_nat(i) or type(i) is str and fullmatch("[0-9]{1,6}",i) for i in trees):
        trees=list(map(int,trees))
    if ranks and (not _key(table.get('templateName')) or type(trees) is not list or
                  not all(map(_nat,trees)) or type(rows) is not dict):
        return _result('unknown','catalog.expertise')
    commands=set()
    for rank in ranks:
        row=rows.get(rank)
        if type(row) is not dict or not _nat(row.get('TREE')):
            return _result('unknown','catalog.expertise.NAME',rank)
        if row['TREE'] not in trees:
            return _result('invalid','catalog.expertise.TREE',trees,row['TREE'])
        if abilities and _keys(row.get('COMMANDS')):
            commands.update(row['COMMANDS'])
    for ability in abilities:
        if ability not in commands:
            return _result('unknown','catalog.skills.COMMANDS',ability)
    snap=observed.get("after") if type(observed) is dict else None
    data=snap if type(snap) is dict else {}
    checked=[]
    if ranks:
        trained=data.get('trained')
        failed=data.get('failedGrant')
        if failed is not None and (not _key(failed) or failed not in ranks):
            return _result('unknown','expertise.failedGrant')
        if trained is not None and not _keys(trained):
            return _result('unknown','expertise.trained-format')
        if failed is not None and failed in (trained or []):
            return _result('unknown','expertise.grant-conflict',failed)
        checked=[rank for rank in ranks if rank in (trained or [])]
        if failed is not None:
            return _result('grant-failed','expertise.grant',failed,False,checked)
        for rank in ranks:
            if rank not in checked:
                return _result('unknown' if trained is None else 'missing','expertise.trained',rank,
                               None if trained is None else False,checked)
    effects={}
    for key in abilities:
        read=data.get('abilities')
        v=read.get(key) if type(read) is dict else None
        effects[key]='present' if v is True else 'missing-after-training' if v is False else 'unobserved'
    if points:
        ledger=data.get('ledger')
        for name in names:
            value=ledger.get(name) if type(ledger) is dict else None
            if not _nat(value):
                return _result('unknown','expertise.ledger.'+name,points.get(name),None,checked,effects)
            if name in points and value!=points[name]:
                return _result('mismatch','expertise.ledger.'+name,points[name],value,checked,effects)
        free=ledger['earned']-ledger['allocated']
        if free!=ledger['free']:
            return _result('mismatch','expertise.balance',free,ledger['free'],checked,effects)
        if ledger['allocated']<len(checked):
            return _result('mismatch','expertise.allocation-floor',len(checked),ledger['allocated'],checked,effects)
    return _result('verified',checked=checked,effects=effects)

def project(result):
    """W10 ordered prerequisite check and separate post-training ability facts."""
    if not result['requested']:
        return [],[]
    def row(field,ok,want,seen,why):
        return dict(component='expertise',field=field,ok=ok,requested=want,observed=seen,reason=why)
    field=result['firstMissing'] or 'expertise'
    ok=None if result['status']=='unknown' else result['ok']
    checks=[row('trained.'+k,True,True,True,'trained') for k in result['checked']]
    if not ok or not checks:
        checks.append(row(field,ok,True if ok else result['expected'],True if ok else result['actual'],
                          'expertise-'+result['status']))
    flags={'present':True,'missing-after-training':False,'unobserved':None}
    effects=[row('abilities.'+k,flags[v],True,flags[v],'ability-'+v) for k,v in result['effects'].items()]
    return checks,effects
