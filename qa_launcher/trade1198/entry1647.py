"""Private W8 pair entry. Called only by Studio after signed preflight and begin."""
import re
import time
from pathlib import Path
from types import FunctionType

import enter616
import fresh_input
import fresh_operator as op
import fresh_queue as q
import phase825
from intake1554 import CASE, ROLES, spec, proof, wire
from swg_test_studio import parity
from swg_test_studio.pull_board import fingerprint, require

ORDER = ('actor','partner')
ERR = 'Preserve original pair'


def _scope(ctx,j):
    require(ctx[1]=='W8' and j['tester']=='W8' and j['id']==CASE and j['recipe']=='give1198'
            and j.get('phase1628') is True and not any(k in j for k in ('phase825','phase1478','birth'))
            and j['spec']==spec() and j['interaction']==proof() and j['status']=='running'
            and j['generation']==wire.GENERATION and j['baseline']['build']==wire.BUILD
            and j['deployment']['member']==wire.MEMBER and j['serial']==1
            and j['driver_active'] is False and not j['events'] and j['action'] is False
            and wire.pin(j['attempt'],32) and wire.pin(j['authorization_sha'])
            and set(j['bindings'])==set(ORDER) and len(set(j['bindings'].values()))==2
            and all(re.fullmatch(r'qa(0[1-9]|10)',s) for s in j['bindings'].values()),ERR)


def _approve(task,guard):
    # Same private prompt namespace as fresh_input.select. Its pair selector is W2 only.
    prompt=('W8 {} {} | Enter World for {}. Send one Return (raw CR, 0x0D, never LF or CRLF) '
            'within 20 seconds. Any other key cancels.\n').format(
                task['slot'],task['role'],CASE).encode('ascii')
    enter=FunctionType(enter616.enter.__code__,dict(vars(enter616),_PROMPT=prompt))
    enter('tester',guard)
    now=time.time_ns()//1000000
    guard()
    return dict({k:task[k] for k in fresh_input.FIELDS},control='enter-world',
                event='keypress',source='tester',processed=now)


def _unknown():
    return dict(process_ended=None,world_entered=None,ordinary_logout=None,frame=None)


def _exit(projection,k):
    # Consume only Studio's authenticated exit1619 projection. A shared end
    # cannot fill a missing lane. Keep a real nonordinary frame independently.
    observation=projection['observations'].get(k,{})
    row=projection['exits'].get(k)
    out=_unknown()
    if type(observation) is dict:
        out['frame']=observation.get('frame')
        if type(observation.get('world_entered')) is bool:
            out['world_entered']=observation['world_entered']
    if type(row) is not dict or projection['shared_ended'] is not True:
        return out
    if row.get('process_ended') is not True or row.get('world_entered') is not out['world_entered']:
        return out
    logout=row.get('ordinary_logout')
    if logout is True and (projection['process_issue'] is not None or k in projection['issues']
            or out['world_entered'] is not True or out['frame']!='loggedOut'
            or observation.get('previous_frame')!='leaving' or observation.get('leave_requested') is not True):
        return out
    out.update(process_ended=True,ordinary_logout=logout if type(logout) is bool else None)
    return out


def run(ctx,job,base,library,worker):
    """Private return to Studio only. No signing, arm, command, retirement or release."""
    _scope(ctx,job)
    require(job['stage']=='creating' and not job.get('births') and callable(worker),ERR)
    args=(ctx,CASE,job['attempt'])
    require(q.check(*args)==job,ERR)
    folder=Path(base)/('fresh-'+job['attempt'])
    owner=finish=None
    stage='directory'
    stop=None
    result=None
    exits={k:dict(process_ended=True,world_entered=False,ordinary_logout=None,frame='notStarted')
           for k in ORDER}
    try:
        folder.mkdir(mode=0o700)
        stage='creation'
        creation=phase825.provision(*args,folder,library)
        if creation['status']!='created':
            stop={k:creation[k] for k in ('status','role','reason','record_stage','refusal') if k in creation}
        else:
            stage='roster'
            j=q.check(*args)
            _scope(ctx,j)
            require(j['stage']=='created' and set(j['births'])==set(ORDER)
                    and all(j[k]==job[k] for k in ('attempt','authorization_sha','bindings','deployment',
                                                    'plan','baseline','generation','member')),ERR)
            slots=j['bindings']
            profiles=parity.profile_set(folder,list(slots.values()))
            tickets={k:phase825.ticket(ctx,j,k) for k in ORDER}
            tasks={k:op._task(j,k) for k in ORDER}
            selected={k:profiles[slots[k]] for k in ORDER}
            for k in ORDER:
                b,t,p=j['births'][k],tasks[k],selected[k]
                require(tickets[k]['recipe']==ROLES[k] and tickets[k]['slot']==slots[k]
                        and t['role']==k and t['mode']==j['recipe'] and t['slot']==slots[k]
                        and t['profile']==fingerprint(p)==b['profile'] and p['scene']=='tatooine'
                        and t['actor_binding']==fingerprint(['object',p['characterId']])
                        and b['account']=='account_'+fingerprint(['user',p['username']])
                        and all(wire.pin(t[key]) for key in ('profile','actor_binding','digest','scope',
                                                               'build','generation','player_utility','setup')),ERR)
            require(all(len({selected[k][key] for k in ORDER})==2 for key in ('characterId','username'))
                    and tasks['actor']['digest']!=tasks['partner']['digest'],ERR)
            stage='driver'
            owner,active=op.admit_profiles(ctx,j,profiles)
            directory=folder/owner['operation']
            directory.mkdir(mode=0o700)
            events={}
            stage='foreground'
            terminal=enter616._terminal()
            pin=fingerprint([tasks,tickets,profiles,owner])
            def guard():
                require(active() is True and enter616._terminal()==terminal,ERR)
                require(fingerprint([tasks,tickets,profiles,owner])==pin,ERR)
                now=time.time_ns()//1000000
                require(now<min(j['deadline'],j['plan']['expires'])*1000
                        and all(0<=now-e['processed']<120000 for e in events.values()),ERR)
                return True
            for role in ORDER:
                stage='enter-'+role
                guard()
                events[role]=_approve(tasks[role],guard)
            stage='handoff'
            guard()
            def register_finish(fn):
                nonlocal finish
                require(finish is None and callable(fn),ERR)
                finish=fn
            stage='worker'
            exits={k:_unknown() for k in ORDER}
            result=worker(dict(job=j,directory=directory,library=library,owner=owner,guard=active,
                               tasks=tasks,tickets=tickets,profiles=selected,events=events),register_finish)
            require(finish is not None,ERR)
            stage='returned'
    except Exception as exc:
        stop=dict(failure=type(exc).__name__)
        for key in ('entry_stage','entry_check'):
            if hasattr(exc,key):
                stop[key]=getattr(exc,key)
    finally:
        if finish is not None:
            try:
                projection=finish()
                require(type(projection) is dict and all(type(projection.get(key)) is dict
                        and set(projection[key])<=set(ORDER) for key in ('exits','observations','issues')),ERR)
                exits={k:_exit(projection,k) for k in ORDER}
            except Exception as exc:
                if stop is None:
                    stop={}
                stop['finish_failure']=type(exc).__name__
    if any(row['process_ended'] is not True or row['ordinary_logout'] is not True for row in exits.values()):
        if stop is None:
            stop={}
        if stage in ('returned','worker'):
            stop['unconfirmed']= [k for k,row in exits.items()
                                  if row['process_ended'] is not True or row['ordinary_logout'] is not True]
    return dict(owner=owner,exits=exits,result=result,stage=stage,stop=stop)
