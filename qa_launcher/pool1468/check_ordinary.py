"""Only detached synthetic profiles and temporary board state."""
import os
from unittest.mock import patch


def exercise(root, state, routes, rejects):
    import ordinary_profiles as op
    from swg_test_studio import pull, pull_board as b
    from swg_test_studio.pull_rehearsal import setup
    from swg_test_studio.store import write_json

    def ref(name):
        path = root/name
        path.parent.mkdir(exist_ok=True)
        path.write_text('synthetic')
        return b.pinned(root, name)

    folder = root.parent/'profiles'
    folder.mkdir(mode=0o700)
    approval = ref('approvals/ordinary')
    receipt = ref('evidence/current')
    procedure = ref('procedures/read')
    conf = setup()
    conf['slots'] = {}
    instance = b.fingerprint('instance')
    generation = b.fingerprint([instance, 'synthetic'])
    state.update(now=100, paused=False, instance=instance, epoch=1, setup=conf, fresh766={},
                 realm=dict(conf, generation=generation, receipt=receipt, observed=99))
    selected = {}
    for role in b.TESTERS:
        key = root.parent/role
        selected[role] = key
        state['members'][role] = dict(actor=role, capabilities=['protocol'], slots=[], surfaces=[],
            authorization=approval, fingerprint=b.make_key(key)['fingerprint'])

    def profile(alias, i):
        write_json(folder/(alias+'.json'),dict(username='synthetic'+str(i),characterId=str(i),scene='tatooine'))
        return op.describe(folder, alias)

    proof = profile('manual', 30)
    original = profile('alpha', 1)
    state['original738'] = dict(slot='alpha', profile=original['profile'], tester='W8')
    tag = 'original_'+original['profile']
    conf['slots']['alpha'] = dict(actor=tag, account=tag, profile=original['profile'], roles=['actor'])
    conf['slots']['old'] = dict(actor='oldactor', account='oldaccount', roles=['actor'])
    legacy = lambda alias, other: proof if alias == 'old' else None
    def bind(role, slot, identity, verifier=legacy):
        return op.bind(root,state,role,slot,folder,roles=['actor'],expected=identity,
                       approval=approval,legacy=verifier)

    import ordinary_accounts as accounts
    from copy import deepcopy
    seed = deepcopy(state)
    login = 'qa'+'a'*13
    def approve(scope):
        assert scope['key']=='create' and scope['account']==accounts.account(login)
        return approval
    options = dict(username=login, live=[], verify=approve)
    def reserve():
        return accounts.reserve(root,seed,'W4','chosen',key='create',approval=approval,expires=200,**options)
    reserved = reserve()
    attempt = reserved['attempt']
    assert 'characterId' not in reserved and op.charged(seed,[])==1
    rejects(reserve)
    rejects(lambda: accounts.reserve(root,seed,'W5','another',key='separate',approval=approval,
        expires=200,username=login,live=[],verify=lambda _:approval))
    renewal = deepcopy(seed)
    def renew(**overrides):
        args = dict(options,expected=b.fingerprint(reserved),expires=300,unused=lambda old: receipt)
        return accounts.renew(root,renewal,attempt,**dict(args,**overrides))
    rejects(renew)
    renewal['now']=200
    frozen=deepcopy(renewal)
    rejects(lambda:renew(expected=b.fingerprint('other')))
    rejects(lambda:renew(unused=lambda _:True))
    rejects(lambda:renew(username='qa'+'b'*13))
    rejects(lambda:renew(live=[(attempt,1)]))
    rejects(lambda:renew(live=[('other',10)]))
    rejects(lambda:renew(expires=200))
    assert renewal==frozen
    successor=renew()
    new=successor['attempt']
    assert new!=attempt and renewal[accounts.RENEWALS][attempt]['original']==reserved
    assert op.charged(renewal,[])==1 and renewal['holds'][new]['locks']==seed['holds'][attempt]['locks']
    rejects(renew)
    with patch.dict(os.environ,{'CODEX_THREAD_ID':routes['W4']},clear=True):
        rejects(lambda:accounts.claim(root,renewal,attempt,**options))
        accounts.claim(root,renewal,new,**options)
        rejects(lambda:accounts.claim(root,renewal,new,**options))
    renewal['now']=300
    consumed=deepcopy(renewal)
    rejects(lambda:accounts.renew(root,renewal,new,expected=b.fingerprint(renewal[accounts.FIELD][new]),
                                  expires=400,unused=lambda _:receipt,**options))
    assert renewal==consumed
    assert pull.occupied(seed)[0]['attempt']==attempt
    with patch.dict(os.environ,{'CODEX_THREAD_ID':routes['W4']},clear=True):
        rejects(lambda:accounts.claim(root,seed,attempt,**dict(options,username='qa'+'b'*13)))
        claimed = accounts.claim(root,seed,attempt,**options)
        rejects(lambda:accounts.claim(root,seed,attempt,**options))
        assert accounts.current(root,seed,attempt,**dict(options,live=[(attempt,1)]))==claimed
        seed['now']=200
        rejects(lambda:accounts.current(root,seed,attempt,**options))
        seed['now']=105
    stopped=deepcopy(seed)
    evidence=dict(exit_ms=102000,observed_ms=103000,source=receipt)
    def close_empty(**changes):
        args=dict(options,expected=b.fingerprint(claimed),empty=lambda _:evidence)
        return accounts.close_empty(root,stopped,attempt,**dict(args,**changes))
    rejects(lambda:close_empty(live=[(attempt,1)]))
    rejects(lambda:close_empty(empty=lambda _:dict(evidence,observed_ms=101000)))
    rejects(lambda:close_empty(empty=lambda _:True))
    assert stopped==seed
    assert close_empty()['status']=='spent-empty' and op.charged(stopped,[])==0
    rejects(close_empty)
    def successor(user):
        return accounts.reserve(root,stopped,'W4','chosen',key='create',approval=approval,
                                expires=200,live=[],username=user,verify=lambda _:approval)
    rejects(lambda:successor(login))
    assert successor('qa'+'b'*13)['attempt']!=attempt and op.charged(stopped,[])==1
    binding = dict(attempt=attempt, reservation=b.fingerprint(claimed), role='actor',expires=200,
                   created_ms=102000,username=login,characterId='47',station=37,galaxy=7,
                   name='Syntheticx',body='object/creature/player/human_male.iff',roadmap='medic_1a')
    def describe_original(alias, registered):
        assert alias=='alpha' and registered==conf['slots'][alias]
        return op.describe(folder,alias)
    separate = root.parent/'separate'
    separate.mkdir(mode=0o700)
    snapshot = deepcopy(seed)
    opts = dict(binding=binding, scene='tatooine', verify=approve, live=[], legacy=legacy)
    def separate_complete(reader):
        return accounts.complete(root,snapshot,attempt,separate,original=reader,**opts)
    rejects(lambda:separate_complete(lambda *_:dict(original,profile=b.fingerprint('wrong'))))
    rejects(lambda:separate_complete(lambda *_:dict(original,account=accounts.account(login))))
    path = separate/'chosen.json'
    assert not path.exists()
    separate_complete(describe_original)
    unchanged = (path.stat(),path.read_bytes())
    pending = deepcopy(seed)
    pending['now']=1200
    def closed(scope):
        assert scope['handoff']==b.fingerprint(binding) and scope['expires']==200
        return dict(observed_ms=104000,logout_ms=105000,exit_ms=106000,source=receipt)
    def rejection(scope):
        assert scope['attempt']==attempt and scope['reservation']==b.fingerprint(claimed)
        assert scope['identity']==op.describe(separate,'chosen')
        return receipt
    def recover(callback, **override):
        return accounts.recover_saved(root,pending,attempt,separate,rejected=callback,
            original=describe_original,**dict(opts,**override))
    with patch.object(accounts,'_save',side_effect=AssertionError('repeated save')):
        rejects(lambda:recover(lambda _: True))
        rejects(lambda:recover(rejection,scene='naboo'))
        rejects(lambda:recover(rejection,binding=dict(binding,characterId='48')))
        assert pending==dict(seed,now=1200)
        rejects(lambda:recover(rejection))
        rejects(lambda:recover(rejection,closed=lambda s:dict(closed(s),exit_ms=200000)))
        assert recover(rejection,closed=closed)==snapshot[accounts.FIELD][attempt]['binding']
        rejects(lambda:recover(rejection))
    assert (path.stat(),path.read_bytes())==unchanged and not pending['holds']
    assert not (separate/'alpha.json').exists()
    late = deepcopy(seed)
    late['now']=1200
    extra = root.parent/'late'
    extra.mkdir(mode=0o700)
    accounts.complete(root,late,attempt,extra,original=describe_original,closed=closed,**opts)
    assert late[accounts.FIELD][attempt]['status']=='bound'
    def complete(handoff):
        return accounts.complete(root,seed,attempt,folder,binding=handoff,scene='tatooine',
                                 verify=approve,live=[],legacy=legacy)
    rejects(lambda:complete(dict(binding,attempt='changed')))
    assert op.charged(seed,[])==1 and not (folder/'chosen.json').exists()
    assert complete(binding)==b.fingerprint(seed[op.FIELD]['chosen'])
    assert op.describe(folder,'chosen')==seed[op.FIELD]['chosen']['identity']
    assert op.charged(seed,[])==0 and not pull.occupied(seed)
    rejects(lambda:complete(binding))
    prior = b.fingerprint([conf,state['members'],state[op.pool.FIELD]])
    state['members']['W3']['slots'] = ['alpha']
    rejects(lambda:bind('W4','alpha',original))
    state['members']['W3']['slots'] = []
    rejects(lambda:bind('W4','alpha',original,None))
    rejects(lambda:bind('W4','alpha',original,lambda *_: original))
    conf['slots']['alpha']['actor'] = 'unverified'
    rejects(lambda:bind('W4','alpha',original))
    conf['slots']['alpha']['actor'] = tag
    state['holds']['taken'] = dict(world=False,locks=['account:'+original['account']])
    rejects(lambda:bind('W4','alpha',original))
    del state['holds']['taken']
    attest = ref('results/separation')
    def separation(claim):
        assert claim['alias'] == 'old' and claim['row'] == conf['slots']['old']
        assert claim['registration'] == conf['slots'].get(claim['slot'])
        assert claim['kind'] == ('registration' if claim['slot']=='alpha' else 'first-use')
        assert claim['identity'] == op.describe(folder,claim['slot'])
        return attest
    def attest_bind(role, slot, identity, verifier=separation):
        return op.bind(root,state,role,slot,folder,roles=['actor'],expected=identity,
                       approval=approval,disjoint=verifier)
    rejects(lambda:attest_bind('W4','alpha',original,lambda _: True))
    roles = list(op.pool.EXTRA)+list(b.TESTERS)
    for i,role in enumerate(roles,1):
        slot = 'alpha' if i == 1 else 'dedicated'+str(i)
        identity = original if i == 1 else profile(slot, i)
        if i <= 2:
            attest_bind(role,slot,identity)
            proof_args = dict(disjoint=separation)
        else:
            if i==3:
                op.bind(root,state,role,slot,folder,roles=['actor'],expected=identity,
                        approval=approval,legacy=legacy,original=describe_original)
            else:
                bind(role,slot,identity)
            proof_args = dict(legacy=legacy)
        if i == 1:
            rejects(lambda:bind('W5',slot,identity))
            duplicate = profile('duplicate',i)
            rejects(lambda:bind('W5','duplicate',duplicate))
        location = folder
        if i==3:
            # Use the separate-root callback through actual assignment and resolution.
            (folder/(slot+'.json')).rename(separate/(slot+'.json'))
            location = separate
            proof_args['original'] = describe_original
        job = state['jobs'][role] = dict(id=role,version=1,epoch=1,status='ready',requester='Controller',
            source=b.pinned(root,'inbox/test'),node_digest=None,priority=i,history=[],
            plan=dict(kind='protocol',procedure=procedure,setup=conf['setup'],roles={'actor':[slot]},
                      requires=[],resources=[],surface=None,world=False,depends=[],expires=300,
                      generation=generation,scenes=['tatooine'],node=None))
        if i == 10:
            rejects(lambda:op.assign(root,state,role,slot,dict(id=role,version=1),live=[('elsewhere',1)]))
        result = op.assign(root,state,role,slot,dict(id=role,version=1),live=[])
        assert 'actor:'+identity['actor'] in job['locks']
        if i == 1:
            assert 'actor:'+tag in job['locks']
        selection = dict(key=role,attempt=result['attempt'],live=[])
        if i==1:
            assigned_lead = deepcopy(job)
        with patch.dict(os.environ,{'CODEX_THREAD_ID':routes.get(role,'original')},clear=True), \
             patch.object(op.managed,'select',return_value=(role,selected.get(role))):
            for action in ('claim','start'):
                op.transition(root,None,state,role,slot,action=action,**selection)
            doc = dict(job['baseline'],id=role,attempt=job['attempt'],tester=role,observed=100,
                       instance=instance,started_utc='synthetic',generation=generation,
                       login_healthy=True,game_healthy=True,endpoint_healthy=True,left_running=True)
            path = 'evidence/'+job['attempt']+'/health'
            (root/path).parent.mkdir()
            write_json(root/path,doc)
            op.transition(root,None,state,role,slot,action='refresh',data=b.pinned(root,path),**selection)
            def resolve():
                return op.resolve(root,state,role,slot,location,**proof_args,**selection)
            assert resolve()['characterId']==str(i)
            if i==3:
                changed = dict(original,actor='actor_'+b.fingerprint('other'))
                rejects(lambda:op.resolve(root,state,role,slot,location,legacy=legacy,
                                           original=lambda *_:changed,**selection))
            if i == 1:
                rejects(lambda:op.resolve(root,state,role,slot,folder,disjoint=lambda _:approval,**selection))
                conf['slots']['old']['account'] = 'different'
                rejects(resolve)
                conf['slots']['old']['account'] = 'oldaccount'
            job.update(driver_active=True,node_started=True,driver_owner=dict(pid=os.getpid(),pool=[slot]))
            rejects(resolve)
            assert op.resolve(root,state,role,slot,location,**proof_args,owner=job['driver_owner'],
                              **selection)['characterId']==str(i)
            job.update(driver_active=False,node_started=False)
            job['locks'].remove('actor:'+identity['actor'])
            rejects(resolve)
            job['locks'].append('actor:'+identity['actor'])
            job['locks'].sort()
            state['epoch']+=1
            rejects(resolve)
            state['epoch']-=1
    assert prior==b.fingerprint([conf,state['members'],state[op.pool.FIELD]])
    import ordinary_participants as group
    for size in (1,2):
        group_state=deepcopy(state)
        lead = deepcopy(assigned_lead)
        key=lead['id']
        group_state['jobs']={key:lead}
        digest=b.fingerprint(lead)
        chosen={roles[n]:'dedicated'+str(n+1) for n in range(1,size+1)}
        def verified(scope):
            assert scope['lead']['attempt']==lead['attempt'] and set(scope['participants'])==set(chosen)
            return approval
        def attach(**overrides):
            opts=dict(key=key,attempt=lead['attempt'],expected=digest,participants=chosen,
                      approval=approval,live=[],verify=verified)
            return group.attach(root,group_state,**dict(opts,**overrides))
        rejects(lambda:attach(live=[('external',9)]))
        rejects(lambda:attach(participants={roles[1]:'alpha'}))
        tokens=attach()
        rejects(attach)
        assert b.fingerprint(lead)==digest and set(tokens.values())==set(group_state['holds'])
        assert op.charged(group_state,[])==size+1
        with patch.dict(os.environ,{'CODEX_THREAD_ID':routes[key]},clear=True):
            args=dict(key=key,attempt=lead['attempt'],live=[])
            for action in ('claim','start','refresh'):
                op.transition(root,None,group_state,key,'alpha',action=action,
                              data=state['jobs'][key]['checked'] if action=='refresh' else None,**args)
            op.resolve(root,group_state,key,'alpha',folder,disjoint=separation,**args)
            rejects(lambda:pull.process(root,None,op.view(root,group_state,key,'alpha'),
                    key,'finish',key,{},None,lead['attempt'],None))
        for tester,token in tokens.items():
            slot=chosen[tester]
            auth=dict(key=key,attempt=token,live=[],verify=verified)
            with patch.dict(os.environ,{'CODEX_THREAD_ID':routes[tester]},clear=True):
                group.claim(root,group_state,tester,**auth)
                rejects(lambda:group.claim(root,group_state,tester,**auth))
                owner=dict(pid=os.getpid(),pool=[slot],operation=token)
                group.start(root,group_state,tester,owner=owner,**auth)
                proofargs=dict(disjoint=separation) if tester==roles[1] else dict(legacy=legacy,original=describe_original)
                location=folder if tester==roles[1] else separate
                def read(owner):
                    return group.resolve(root,group_state,tester,slot,location,owner=owner,**auth,**proofargs)
                rejects(lambda:read(dict(owner,pool=['alpha'])))
                assert read(owner)['characterId']==str(roles.index(tester)+1)
        for tester,token in tokens.items():
            with patch.dict(os.environ,{'CODEX_THREAD_ID':routes[tester]},clear=True):
                def end(live):
                    return group.finish(root,group_state,tester,key=key,attempt=token,live=live,
                                        verify=verified,closed=lambda _:receipt)
                rejects(lambda:end([(token,1)]))
                end([])
                rejects(lambda:end([]))
        assert op.charged(group_state,[])==1 and lead['status']=='running'
    print('Pair and trio share one lead job with independent driver ownership and exit')
    mirrors = [(job['attempt'],1) for job in state['jobs'].values()]
    assert op.charged(state,mirrors)==10
    state['jobs']['W4'].update(status='quarantined',tester_detached={'ended':True})
    assert op.charged(state,[])==10
    job = state['jobs']['W4']
    report = dict(cleanup=dict(sessions_closed=True))
    proof = dict(tester='W4',attempt=job['attempt'],scope='client_exit_only',client_pid=42,observed_at=99,
                 summary=b.fingerprint('summary'),timeline=b.fingerprint('timeline'),
                 lease=b.fingerprint('member'),report_sha256=b.fingerprint(report))
    job.update(report=report,report_sha256=b.fingerprint(report),exit_proof=proof,
               tester_detached=dict(manager='W1',reviewed_at=100,proof=b.fingerprint(proof)))
    assert op.charged(state,[])==9 and op.charged(state,mirrors)==10
    job['peer_uncertain']=True
    assert op.charged(state,[])==10
    job['peer_uncertain']=False
    rejects(lambda:op.charged(state,mirrors+[('more',1)]))
    print('Ten ordinary assignments, unchanged legacy profiles, detached and mirrored capacity passed')
