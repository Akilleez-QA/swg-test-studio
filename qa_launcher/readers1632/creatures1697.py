"""Offline comparison of four effective hunt rows. No I/O or scene discovery.
Table is the same assertion-enabled DTII/0001 reader used by huntInputs1691.
Studio verifies the original loaded winner and loot provenance externally.
"""
from hashlib import sha256
from struct import error as StructError
from re import fullmatch

PATH='datatables/mob/creatures.iff'
ROUTE='62451ef51c7b9c376b6f2d7446e24dbdbeb5efcce04bf6bf7b2ec46f18b4a599'
SCHEMA='2fdf84eac8f248336a021a400c5322ac24a0784a2aac5c24fc46f1c62826098e'
# name, compiled where, actual loot scene, stock site predicate, compiled row SHA
ROWS={
 '904':('ep3_slaver_blackscale_enforcer','slave_camp','kashyyyk_rryatt_trail','scene',
        '260662dea548621ed3daf04069a72a8e87424f1b794fe63e7fcabe18a7c981fe'),
 '908':('jabba_thug','tatooine','tatooine','scene',
        '0d98d30e39cd8fe703bc895f15b5e5c3b84466c5a293137d83bd4517c344bde8'),
 '909':('mand_bunker_blksun_assassin','dwb','yavin4','outdoor',
        'e1de3aaa2c8cd37f39a99d180c761912122e290c38d417e77ae42fd2a76988a4'),
 '910':('warren_huurton_hostile','dantooine','dantooine','object/building/general/bunker_warren_01.iff',
        'd8d47254b52d5e56043b6eb3e9454f49dd549abac7951f48ca07848f7244eca3')
}

SOURCE={
    '904': 'a6dd244c9a26f558fe7a32668094500d9fe31469388d79627afe20d4ab8053d9',
    '908': '5094eaf213a44067d2f859acc583eb5ac051157d37c9a0b66fac271e4082c3c7',
    '909': 'eb86b359edc927dd28e32cf4bcfa8cd8be58d5ecb6addd22699e601fa286da3b',
    '910': '6e1202e7fb2e77ce05a3978e6243a3480136aa856c0681d88fe90e6301075afc',
}

def digest(b):
    return sha256(b).hexdigest()

def pin(v):
    return type(v) is str and fullmatch('[0-9a-f]{64}',v) and int(v,16)>0

def match1697(inputs,creatures,job,record,*,authenticate,Table):
    """Return independent observations. None indicates insufficient evidence."""
    out=dict(sha256=None,first=None,tickets={k:dict(key=r[0],matched=None,issues=[]) for k,r in ROWS.items()})
    def note(field,expected,actual=None,ticket=None):
        issue=dict(ticket=ticket,field=field,expected=expected,actual=actual)
        if ticket is not None:out['tickets'][ticket]['issues'].append(issue)
        if out['first'] is None:out['first']=issue
        return out
    if not __debug__:return note('parser','assertions enabled')
    if type(creatures) is not bytes or not creatures:return note(PATH,'original effective bytes')
    out['sha256']=digest(creatures)
    try:
        w=authenticate(record)
    except Exception:
        w=None
    if not isinstance(w,dict):return note('provenance','authenticated original receipt')
    for k in ('generation','build'):
        expected=job.get(k) if isinstance(job,dict) else None
        if not pin(expected) or w.get(k)!=expected:
            return note(k,expected or 'original digest',w.get(k))
    for k,expected in [('path',PATH),('loaded',out['sha256']),('built',out['sha256']),('huntMethods',ROUTE)]:
        if w.get(k)!=expected:return note(k,expected,w.get(k))
    if not isinstance(inputs,dict) or inputs.get('huntMethods')!=ROUTE:
        return note('W6.huntMethods',ROUTE)
    try:
        t=Table(creatures)
        schema=digest(t.header[24:])
        if schema!=SCHEMA:return note('DTII.schema',SCHEMA,schema)
    except (AssertionError,ValueError,IndexError,StructError,UnicodeError,OverflowError):
        return note('DTII','valid complete 0001 table','invalid')
    for n,(key,where,scene,scope,pinned) in ROWS.items():
        entry=out['tickets'][n]
        try:
            route=inputs['tickets'][n]
            src=route['creatures'][key]
            expected=dict(BaseLevel=src['level'],difficultyClass=src['difficulty'],
                          template=src['template'],where=where,scene=scene,scope=scope,compiledSHA256=pinned)
        except (KeyError,TypeError):
            note('W6.reference',key,None,n)
            continue
        if src.get('rowSHA256')!=SOURCE[n]:
            note('W6.rowSHA256',SOURCE[n],src.get('rowSHA256'),n)
            continue
        if any(expected[k] is None for k in expected):
            note('W6.source','complete pinned source row',None,n)
            continue
        entry['sourceSHA256']=src['rowSHA256']
        matches=[r for r in t.raw if r[0]==key.encode()+b'\0']
        entry['occurrences']=len(matches)
        if len(matches)!=1:
            note('occurrences',1,len(matches),n)
            entry['matched']=False
            continue
        row=t.row(key)
        entry['actual']=actual=dict(BaseLevel=row['BaseLevel'],
            difficultyClass={0:'NORMAL',1:'ELITE',2:'BOSS'}.get(row['difficultyClass'],row['difficultyClass']),
            template=row['template'],where=row['where'],scene=route.get('scene'),scope=route.get('scope'),
            compiledSHA256=digest(b''.join(matches[0])))
        for k,v in expected.items():
            if type(actual[k]) is not type(v) or actual[k]!=v:note(k,v,actual[k],n)
        if actual['scene'] is not None and actual['scope'] is not None:
            entry['matched']=not entry['issues']
    return out
