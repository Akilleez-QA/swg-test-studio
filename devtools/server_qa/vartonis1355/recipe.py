"""A passive recipe for the existing Vartonis case. No character selector or entry point."""
from hashlib import sha256
from pathlib import Path
from math import dist,isfinite
import json

CASE = 'W6-946-vartonis'
COMMIT = '2795afa96e36f2f29f00e57173038fd45c4adf15'
SCRIPTS = {
    'mustafar': 'b6472d6256fd79f20f6090f14ef2c65f7460a1e14637bebd90c5f6ee05cbdc14',
    'obiwan_event_manager': 'c52ce2fb722575239b81a8aab43723f18da2514cfa5c47fa9f9d278c38734790',
    'obiwan_minion_ops': '4cea65a8dfed20f2475c079783f91dc0a204cab24ff9d517e1cfe76378d83347',
}
TRIALS = tuple('quest/som_kenobi_'+suffix for suffix in (
    'collectors_business_1','cursed_shard_2','hidden_treasure_2','historian_2',
    'moral_choice_1','reunite_shard_3','samaritan_1','serpent_shard_1','symbiosis_1'))
MAIN='quest/som_kenobi_main_quest_3'
VISIBLE=MAIN+'_visible'
PHASES=('PARENT','VISIBLE','KILL_MAIN','KILL_VISIBLE','CLEAR_WAIT_TASKS',
        'CLEAR_WAIT_SIGNAL','FLAG','READ')
STONE='object/tangible/dungeon/mustafar/obiwan_finale/obiwan_finale_entrance_stone.iff'

def need(ok):
    if not ok:
        raise ValueError('Unverified solo fixture. Retain any spent phase.')

def recipe():
    return dict(case=CASE, tickets=['SWG-946','SWG-1196'], scope='C766AUTO',
                recipe='vartonis946',actors=1,fresh=True,ordinary=True,solo=True,
                scene='tatooine',destination='mustafar',outside=[-2694,42,6077],
                setup=dict(profession=None,variant='regular',completed=list(TRIALS),
                           active={MAIN:12,VISIBLE:3},grant_rewards=False),
                proof=dict(stone=STONE,command='ITEM_USE',count=1,
                           instance='obiwan_crystal_cave',room='mainroom'))

def verify_package(raw):
    need(sha256(raw).hexdigest()=='b71e706af0823e0640e05920ee312f0832fd293674392b70b0fc0b6717aa111e')
    p=json.loads(raw)
    need(p['commit']==COMMIT and len(p['inputs'])==3 and
         {Path(k).stem:v['forward'] for k,v in p['inputs'].items()}==SCRIPTS)

def readback(rows):
    # Task masks are the actual owner PLAY8 stored bits, not isTaskComplete
    # (that predicate also returns true for completed parent quests).
    need(type(rows) is dict and set(rows)==set(TRIALS))
    for row in rows.values():
        need(set(row)=={'completed','rewardReceived','activeMask','completedMask'}
             and row['completed'] is True and row['rewardReceived'] is False
             and all(type(row[k]) is int and row[k]==0 for k in ('activeMask','completedMask')))

def pre_use(binding, receipts, outside):
    """Consume already authenticated, same-run evidence. Never emits an action."""
    need(binding['case']==CASE and binding['fresh'] is True and binding['ordinary'] is True
         and binding['exclusive'] is True and binding['variant']=='regular'
         and binding['sources']==SCRIPTS and binding['participantTrace'] is True
         and binding['scene']=='mustafar' and binding['caveAvailable'] is True)
    keys=('actor','generation','attempt','creation')
    need(all(type(binding[k]) is str and binding[k] for k in keys))
    need(len(receipts)==len(PHASES))
    prior=binding['creation']
    seen={prior}
    for phase,r in zip(PHASES,receipts):
        need(all(r[k]==binding[k] for k in keys) and r['phase']==phase and
             r['prior']==prior and r['digest'] not in seen and r['observed'] is True
             and (phase=='READ' or r['spent'] is True))
        if phase!='PARENT':need(r['bootstrapProcessed'] is True)
        prior=r['digest']
        seen.add(prior)
    need(all(type(outside[k]) is type(v) and outside[k]==v for k,v in binding.items())
         and outside['prior']==prior)
    readback(outside['trials'])
    need(outside['G946'] is True and outside['G946X']=='G946X regular main=12 visible=3 raw=Integer value=1 pending=false'
         and outside['template']==STONE and outside['scene']=='mustafar'
         and outside['active']=={MAIN:[12,1],VISIBLE:[3,1]}
         and all(type(x) is int for pair in outside['active'].values() for x in pair)
         and type(outside['flag']) is int and outside['flag']==1
         and outside['origin']=='creation-fixture' and outside['tick']==outside['v6Tick']
         and type(outside['v6Tick']) is int and type(outside['tick']) is int and outside['tick']>=0
         and all(outside[k] is False for k in ('completedLair','retryMarker','grouped','god',
             'mounted','pending','priorUse','inside','otherPlayers60m','priorInstance'))
         and all(outside[k] is True for k in ('ground','visible','stationary','exterior','traceBound')))
    for p in (outside['position'],outside['stone']):
        need(type(p) is list and len(p)==3 and all(type(v) in (int,float) and isfinite(v) for v in p))
    need(0<dist(outside['position'],outside['stone'])<6 and
         dist(outside['position'],recipe()['outside'])<=10)
    return prior

def creation_intent(current, reserve_once, account_commitment, name_commitment):
    """Called by the signed C766 creation supervisor before the sole birth send.

    current and reserve_once belong to the host. A digest identifies the request,
    it does not authorize it. No CLI or caller-provided board snapshot.
    """
    import re
    j=current()
    need(j['id']==CASE and j['status']=='running' and j['stage']=='creating'
         and j['spec']==recipe() and j['recipe']=='vartonis946' and j['action'] is False
         and not j['events'] and not {'birth','births','pending','interaction','phase825'}&j.keys()
         and j['deployment']['sources']==SCRIPTS and j['deployment']['participantTrace'] is True
         and j['plan']['designated']==j['tester'] and j['plan']['kind']=='protocol'
         and j['plan']['generation']==j['generation'] and j['plan']['scenes']==['tatooine','mustafar']
         and list(j['bindings'])==['actor'] and 'slot:'+j['bindings']['actor'] in j['locks']
         and j['plan']['roles']=={'actor':[j['bindings']['actor']]})
    need(all(type(v) is str and re.fullmatch('[a-f0-9]{64}',v) and int(v,16) for v in
             (account_commitment,name_commitment,j['authorization_sha'],j['member'],j['generation']))
         and account_commitment!=name_commitment and re.fullmatch('[a-f0-9]{32}',j['attempt'])
         and int(j['attempt'],16))
    body={k:j[k] for k in ('id','attempt','generation','authorization_sha','member','tester','recipe')}
    body.update(slot=j['bindings']['actor'],account=account_commitment,name=name_commitment,
                expires=min(j['deadline'],j['plan']['expires']),variant='regular',trials=list(TRIALS))
    raw=json.dumps(body,sort_keys=True,separators=(',',':')).encode('ascii')
    receipt=reserve_once(j['attempt'],raw)
    need(receipt==sha256(raw).hexdigest() and current()==j)
    return receipt

TRACE_MANIFEST='8a5f31e052218da3b276c3052de07a89aad9d38f2d8ceb8d52b4b6c2925d2ca5'

def trace_inputs(raw):
    need(sha256(raw).hexdigest()==TRACE_MANIFEST)
    rows=json.loads(raw)
    need(len(rows)==4 and {Path(k).stem:v['before'] for k,v in rows.items()}==
         {**SCRIPTS,'obiwan_lair_boss':'ec02a2edfa3402999ea31a443f8c75dcf574dbbe0b6531d6063224ae5e048dc4'})
    return {Path(k).stem:v['after'] for k,v in rows.items()}

def trace_window(current, raw, tag, now, until):
    """Private encoding only. The authenticated host owns reservation and I/O."""
    import re
    j=current()
    need(j['case']==CASE and j['matchedSources']==trace_inputs(raw)
         and j['ordinary'] is True and j['fresh'] is True and j['exclusive'] is True
         and j['pedestalReached'] is False and j['pending'] is False and j['armed'] is False
         and j['actor']==j['creationActor'] and re.fullmatch('[1-9][0-9]{0,18}',j['actor'])
         and 1<int(j['actor'])<2**63 and re.fullmatch('obi[a-z0-9]{1,17}',tag)
         and j['tag']==tag and j['stage']=='outside' and j['scene']=='mustafar'
         and type(now) is type(until) is int and 0<now<until<=min(now+3600000,j['endMs']))
    return (CASE+'.arm',('%s %s %d %d'%(tag,j['actor'],now,until)).encode('ascii'),tag+'.1356.tsv')
