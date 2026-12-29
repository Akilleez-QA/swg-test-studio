"""W2-only C766 signed-transaction adapter. No standalone queue or signer."""
import secrets,re,hashlib
from pathlib import Path
from copy import deepcopy
import fresh_queue as q
import fresh_capacity as capacity
from swg_test_studio.pull_board import transaction,verify,audit
from dispatch import SPECS,PAIR,GUILD_ONLY,GAME,CHAT,SETUP,PARENT,fingerprint,need,_hex

CASE,WHO,ROLES,SOURCES=SPECS[PAIR]
ROOT=Path(__file__).resolve().parent
# No emitted package, appointment or accepted generation exists for this input.
RELEASE=None

def definition(root):
    refs=[]
    for code,digest in SOURCES.items():
        ref={'path':'implementation/'+code+'/TEST.md','sha256':digest}
        verify(root.parent,ref,{'implementation'})
        refs.append(ref)
    proof=dict(kind='player_interaction',roles=list(ROLES),source_sha=refs[0]['sha256'],
               action='guild-war',shared=refs[1],immediate=['offer','accept','surrender','disband'])
    spec=dict(scope='C766AUTO',case=CASE,tester=WHO,recipe=PAIR,actors=2,scene='tatooine',
              ordinary=True,fresh=True,proof=proof,setup=dict(roles={r:dict(profession=None) for r in ROLES}))
    interaction=dict(case=CASE,recipe=PAIR,source_sha=proof['source_sha'],proof_sha=fingerprint(proof),
                     owners=dict.fromkeys(ROLES,WHO))
    parent=fingerprint([CASE,'Controller',refs])
    return dict(id=CASE,requester='Controller',source=refs[0],input=refs[0],sources=refs,
        parent=parent,tester=WHO,recipe=PAIR,spec=spec,interaction=interaction,
        request_sha=fingerprint([spec,refs,parent,interaction]))

def exclusive(state,req,existing=False):
    names={x.lower() for x in SOURCES}
    for table in ('jobs','fresh766','fresh825','holds'):
        for key,row in state.get(table,{}).items():
            if existing and table=='fresh766' and key==CASE:continue
            for label in [key,row.get('id',''),row.get('case','')]:
                need(re.sub('^(?:controller|w[0-9]+)-','',label.lower().replace('_','-')) not in names,'duplicate')
            for ref in [row.get('input'),row.get('source'),*row.get('sources',[])]:
                if isinstance(ref,dict):
                    need(all(ref.get('path')!=r['path'] and ref.get('sha256')!=r['sha256'] for r in req['sources']),'spent-source')

def accepted(root,state):
    need(RELEASE is not None,'no measured W2-only guild292 successor')
    r=state['realm']
    need(not state.get('paused') and q.realm.healthy(state) and r['instance']==state['instance']
         and r['generation']!=PARENT and r['setup']==SETUP and 'tatooine' in r['scenes'],'realm')
    q.realm.validate_setup(r)
    verify(root,r['receipt'],{'evidence'})
    need(not any(h.get('world') for h in state['holds'].values()) and not any(
        j.get('pending') or j.get('world') and not q.pull.pull_window.shared(j)
        for j in q.pull.active(state) if j['status']!='parked' and not q.pull.offline(j)),'service-lock')
    dep=RELEASE.accepted(root,state)
    need((dep['input_sha'],dep['auto766'],dep['player_source'])==GUILD_ONLY and dep['generation']==r['generation']
         and dep['build']==r['build']==GAME and dep['chat']==CHAT and dep['setup']==SETUP and
         all(_hex(dep[k]) for k in ('manifest','client','player_utility','revision')),'deployment')
    return dep

def offer(root,state,req,dep):
    exclusive(state,req)
    capacity.ledger(state)
    # No existing reservation for a first request. Charge every current owner.
    need(CASE not in state.get("fresh766",{}),"prior reservation")
    trial=dict(state,fresh766={**state.get("fresh766",{}),CASE:dict(req,status="queued")})
    member,busy=q._available(root,trial,trial["fresh766"][CASE])
    count,_=q._resources(state)
    need('resource:guild292' not in busy,'occupied')
    slots=capacity.reserve(req['spec'],10-count,busy.union(state['setup']['slots']),interaction=req['interaction'])
    attempt=secrets.token_hex(16)
    need(attempt not in state.get('fresh_actors',{}) and all(j.get('attempt')!=attempt for j in state.get('fresh766',{}).values()))
    r=state['realm'];now=state['now']
    plan=dict(kind='protocol',designated=WHO,roles={k:[s] for k,s in slots.items()},surface=None,
       resources=['guild292'],requires=[],depends=[],node=None,world=False,scenes=['tatooine'],
       setup=r['setup'],generation=r['generation'],expires=now+3600,procedure=req['input'])
    j=dict(deepcopy(req),status='queued',version=1,stage='awaiting-assignment',history=[])
    q.pull.change(j,'assigned',stage='offered',issued=now,deadline=now+q.pull.TTL,serial=1,
        member=member,attempt=attempt,epoch=state['epoch'],plan=plan,baseline=q.realm.baseline(r),realm=r,
        generation=r['generation'],deployment=dep,revision=dep['revision'],world=False,bindings=slots,
        locks=sorted(['slot:'+s for s in slots.values()]+['resource:guild292']),driver_active=False,
        started=None,events=[],action=False)
    j['authorization_sha']=q._authorize(state,j)
    return j

def check(root,state,j):
    req=definition(root)
    need(all(j[k]==v for k,v in req.items()) and j['history']==[] and j['serial']==1,'request')
    exclusive(state,req,True)
    member,busy=q._available(root,state,j)
    need(j['epoch']==state['epoch'] and j['member']==member and j['authorization_sha']==q._authorize(state,j)
         and j['baseline']==q.realm.baseline(state['realm']) and j['deployment']==accepted(root,state)
         and j['revision']==j['deployment']['revision'] and j['issued']<=state['now']<min(j['deadline'],j['plan']['expires'])
         and j['locks']==sorted(['slot:'+s for s in j['bindings'].values()]+['resource:guild292'])
         and j['plan']['roles']=={k:[s] for k,s in j['bindings'].items()} and CASE not in state['holds']
         and not busy.intersection(j['locks']) and j['world'] is False,'drift')
    q.realm.check_plan(state,j,j['plan'])

def intake(ctx):
    root,who,_=ctx
    need(who=='W1' and RELEASE is not None,'inactive')
    with transaction(*ctx) as (con,state):
        req=definition(root)
        j=offer(root,state,req,accepted(root,state))
        state.setdefault('fresh766',{})[CASE]=j
        check(root,state,j)
        q._protect(con)
        audit(con,who,'fresh-request',CASE,{'request_sha':req['request_sha']})
        audit(con,who,'fresh-assign',CASE,q.public(j))
        return q.public(j)

def begin(ctx,attempt):
    need(ctx[1]==WHO and RELEASE is not None,'inactive')
    with transaction(*ctx) as (con,state):
        j=state['fresh766'][CASE]
        need(j['status']=='assigned' and j['attempt']==attempt and not j['started'] and not j['events']
             and not j['action'] and not j['driver_active'],'spent')
        check(ctx[0],state,j)
        q.pull.change(j,'running',started=state['now'],deadline=state['now']+1800,stage='creating')
        audit(con,WHO,'fresh-accept',CASE,q.public(j))
        return deepcopy(j)
