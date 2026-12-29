"""Passive observation for a single original W4 gate. No reads outside its server process."""


KEY={'gcw':'gcwraid','generic':'genericRaids'}
TARGET={'stock':('true','false'),'reversed':('false','true')}
ROUTES=('initialize','timer','force','dispatch')
TOKENS=('absent','empty','true','false','0','1','other')


def token(raw):
    if raw is None:return 'absent'
    if type(raw) is not str:raise ValueError('raw-type')
    if not raw:return 'empty'
    return raw if raw in ('true','false','1','0') else 'other'


def inspect1675(scope, row, verified):
    """One preselected original gate. verified authenticates the whole scope and ordered row."""
    if not callable(verified) or verified(scope,row) is not True:
        return {'issue':'unverified'}
    issues=[]
    observed={}
    def check(field,expected,actual):
        if type(actual)!=type(expected) or actual!=expected:
            issues.append(dict(field=field,expected=expected,actual=actual))
    def result():
        return dict(issue=issues[0]['field'] if issues else None,issues=issues,observed=observed)
    if not isinstance(scope,dict) or not isinstance(row,dict):return {'issue':'binding'}
    for k in ('attempt','build','generation','processStart','configuration','kind','controller','route'):
        if type(scope.get(k)) is not str or not scope[k]:
            return {'issue':'scope.'+k}
    kind=scope['kind']
    if kind not in KEY or scope['configuration'] not in TARGET or scope['route'] not in ROUTES:
        return {'issue':'scope.variant'}
    for k in ('life','ordinal','invocation','pid'):
        if type(scope.get(k)) is not int or scope[k]<=0:return {'issue':'scope.'+k}
    if not scope['controller'].isascii() or not scope['controller'].isdigit() or not 1<int(scope['controller'])<2**63:
        return {'issue':'scope.controller'}
    for k in ('attempt','build','generation','processStart','controller','life','ordinal','invocation','pid'):
        check(k,scope[k],row.get(k))
    check('phase','dispatch1675',row.get('phase'))
    f=row.get('fields')
    m=f.get('settings') if isinstance(f,dict) else None
    if not isinstance(m,dict):
        check('gate-and-settings',True,False)
        return result()
    check('authoritative',True,f.get('authoritative'))
    check('fields.phase','gate',f.get('phase'))
    check('kind',kind,f.get('kind'))
    check('route',scope['route'],f.get('route'))
    check('key',KEY[kind],f.get('key'))
    gate=f.get('enabled')
    check('gate',m.get(KEY[kind])=='true',gate)
    check('settings.pid',str(scope['pid']),m.get('pid'))
    check('settings.controller',scope['controller'],m.get('controller'))
    check('settings.kind',kind,m.get('kind'))
    check('settings.gate',str(gate).lower(),m.get('gate'))
    if issues:return result()
    for k in ('gcwraid','genericRaids','endgame'):
        t=m.get(k)
        if t not in TOKENS:
            check(k+'.measured',True,False)
            continue
        observed[k]=dict(token=t,present=t!='absent',defaulted=t=='absent',
                         effective=t=='true' or (k=='endgame' and t=='1'))
    for k,want in zip(('gcwraid','genericRaids'),TARGET[scope['configuration']]):
        check(k+'.explicit',want,m.get(k))
    if 'endgame' in observed:
        end=observed['endgame']
        check('endgame.reader',str(end['effective']).lower(),m.get('enabled'))
        check('endgame.enabled',False,end['effective'])
        if end['token'] in ('empty','other'):check('endgame.wellFormed',True,False)
        event=m.get('event')
        if event not in ('true','false','unknown'):check('event.measured',True,False)
        end['running']=None if event not in ('true','false') else event=='true'
        end['active']=end['effective'] and event=='true'
        check('endgame.activeReader',str(end['active']).lower(),m.get('active'))
        check('endgame.active',False,end['active'])
    observed['gate']=gate
    return result()
