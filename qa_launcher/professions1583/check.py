"""One synthetic composition fixture, no live job or resource access."""
import sys, json
from pathlib import Path
from copy import deepcopy
from unittest.mock import patch
from contextlib import ExitStack
sys.path[:0]=[str(Path(__file__).resolve().parent)]
import compose1591 as c

def fixture(n):
    f=c.identity1584._hash
    j=dict(attempt=n*32,bindings={'actor':'fixture'},authorization_sha=f(1),member=f(2),
           generation=f(n),serial=1,plan=dict(expires=10),recipe='synthetic')
    actor=n*4
    b=dict(status='created',roster_confirmed=True,actor='actor_'+f(['object',actor]),
           slot='fixture',attempt=j['attempt'],created_ms=1)
    j['birth']=dict(b,creation_receipt_sha=f([j['authorization_sha'],b,j['member'],j['generation'],1]))
    slot=dict(slot='hold_r',template='object/test.iff',certified=True)
    req=dict(template='fixture',creation='start',progression=dict(fixture=dict(level=2)),
             expertise=dict(trained=['skill'],abilities=['effect']),equipment=[slot])
    entry=dict(templateName='fixture',strClassName='synthetic',creation='start',skills=['start_skill'],
               firstSkill='start_skill',creationKeys=['start'],startingTemplateName='fixture',selectable=True,
               progressionSources=dict(fixture=dict(levelBased=True,levels=[2],skills=[],requirements={},xpTypes=[])),
               expertiseTrees=[1],expertiseByName=dict(skill=dict(TREE=1,COMMANDS=['effect'])))
    state=dict(template='fixture',profession='synthetic',progression=dict(after=dict(fixture=dict(level=2))),
               expertise=dict(after=dict(trained=['skill'],abilities=dict(effect=False))),
               equipment=dict(after=[dict(slot,actor=actor,item='123456',slotItem='123456',parent=actor)]))
    setup=dict(status='ready',actor=actor,attempt=j['attempt'],generation=j['generation'],
               observed_ms=2,recipe=j['recipe'],profession1583=state)
    meta=dict(ticket='SWG-404',build=f(8),attempt=j['attempt'],evidence=f([n,9]),
              action=False,setup_ms=5,gameplay_ms=0)
    return dict(job=j,setup=setup,meta=meta,requested=req,entry=entry,starter=['fixture','start','start_skill'])

def run(b):
    original=deepcopy(b)
    out=c.compose('fixture',authenticate=lambda tag:b if tag=='fixture' else None)
    assert b==original
    return out

with ExitStack() as stack:
    spies=[stack.enter_context(patch.object(m,'verify',wraps=m.verify)) for m in
           (c.identity1584,c.progression1584,c.expertise1584,c.equipment1584)]
    try:c.compose(dict(verified=True),authenticate=lambda _:None)
    except ValueError as e:assert str(e)=='unverified-record'
    else:raise AssertionError()
    assert not any(s.called for s in spies)
    a,b=fixture('3'),fixture('4')
    out=run(a)
    assert out['setup']=='verified' and out['effects'][0]['status']=='mismatch',out
    assert [s.call_count for s in spies]==[1,1,1,1]
    b['requested']=dict(template='fixture',creation='start')
    other=run(b)
    assert other['attempt']!=out['attempt'] and other['effects']==[] and other['setup']=='verified'
    assert [s.call_count for s in spies]==[2,1,1,1]
    assert run(dict(a,setup=b['setup']))['first']['field']=='setup.binding'
    assert [s.call_count for s in spies]==[3,1,1,1]
    stop=dict(component='equipment',ok=False,field='equipment.hold_r',reason='fixture-stop',requested=True)
    assert run(dict(a,setup=dict(a['setup'],status='hold'),stop=stop))['first']['reason']=='fixture-stop'
    a['setup']['profession1583']['equipment']['after'][0].pop('certified')
    r=run(a)
    assert r['first']['observed']['state']=='absent' and r['effects'][0]['owner']=='Studio/W1'
    assert '123456' not in json.dumps(r)
    try:run(dict(a,meta=b['meta']))
    except ValueError as e:assert str(e)=='attempt-binding'
    else:raise AssertionError()
state = b['setup']['profession1583']
state.pop('profession')
assert run(b)['first']['observed']['state']=='absent'
state['profession']=None
assert run(b)['first']['observed']['state']=='unknown'
state['profession']='other'
assert run(b)['first']['status']=='mismatch'
print('A1591 synthetic composition OK')
