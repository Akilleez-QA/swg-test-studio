"""Read only an authenticated hosted observation, never raw client messages."""
import math
import re

WHY={
 'no-proc':('natural trigger','Lucky Break on the first defender','No proc on either defender'),
 'final-proc':('natural trigger','An eligible hit after the proc','Proc on the last defender'),
 'later-state':('buff state','First activation and active buff on the next hit','Activation or later Lucky state missing'),
 'first-threshold':('initial chance','Initial ordinary roll allows a noncritical hit','Threshold absent or guaranteed critical'),
 'inputs-changed':('cached inputs','Same cached inputs on both hits','Hit inputs differ'),
 'impact':('impact','Two successful positive damage records','At least one missing positive impact'),
 'queue-crc':('command','Matching area queue CRC','Server CRC mismatch'),
 'client-unverified':('command','Matching ordinary command confirmation','Command not verified'),
 'observer-unknown':('server observer','Bound ordered hit records','Observer returned unknown'),
 'observer-inconclusive':('critical comparison','Native later critical boolean','No native comparison'),
 'pending':('server observer','Finished ordered receipt','No observation yet'),
}

def need(x):
    if not x:
        raise ValueError('Unbound SWG-687 report')

def project(task,obs,*,complete,setup_labels=(),elapsed_ms=None):
    """Caller verifies signed task, observation, events and custody before projection.
    elapsed_ms is measured gameplay only or None. complete is host1077.complete.
    """
    need((task['id'],task['tester'],task['mode'],task['kind'])==
         ('Controller-P05-687','W3','smuggler687','ordinary'))
    for key,n in [('attempt',32),('build',64),('generation',64)]:
        need(re.fullmatch('[a-f0-9]{%d}'%n,task[key]))
    need(obs['mode']==task['mode'] and (elapsed_ms is None or type(elapsed_ms) is int and elapsed_ms>=0))
    sent=obs['area']['sent']
    need(sent is None or type(sent) is bool)
    receipts=obs['receipts']
    stages=['setup','cast','first','area','result']
    need(set(receipts)==set(stages[:len(receipts)]) and all(re.fullmatch('[a-f0-9]{64}',v) for v in receipts.values()))
    out=dict(ticket='SWG-687',attempt=task['attempt'],build=task['build'],generation=task['generation'],
             elapsed_ms=elapsed_ms,area_sent=sent,command_matched=None,action_ran=False if sent is False else None,
             evidence=dict(receipts),outcome='inconclusive',owner='Studio/W1',hits=[],trigger=None,
             expected='Later eligible hit critical under active Lucky Break',actual=None,first_failed=None,
             correction=None)
    m=obs['measurement']
    issue=obs['issue']
    if m is None:
        need(obs['measured'] is False and type(issue) is str and
             re.fullmatch(r'(setup|cast|first|area|result)-hold(-sm-[a-z0-9-]{1,45})?|'
                          r'(assignment|(setup|cast|first|area|result)-receipt|(cast|area)-publication|'
                          r'(setup|area)-(prepare|decision|send|ack))-incomplete',issue))
        if issue.startswith('setup-hold-'):
            need(issue[len('setup-hold-'):] in setup_labels)
        out.update(first_failed=issue.split('-hold')[0].removesuffix('-incomplete'),
                   expected='Accepted bound stage and next receipt or command confirmation',
                   actual=issue,correction='Preserve the first guard label and consumed receipt at this stage. '
                   'If missing retain expected and observed guard values in the same proof. Never resend.')
        if issue.startswith('setup-hold-'):
            out.update(expected='Pass the identified A1476 ordinary setup guard',
                       correction='Use the bound setup phase and predicate to correct only that prerequisite. '
                       'For sm-unclassified retain the first unprojected guard in this same proof.')
        return out
    need(m['native']==task['build'] and m['generation']==task['generation'] and
         m['receipts']==receipts and len(receipts)==5 and m['issue']==issue and
         m['measured'] is obs['measured'] and type(m['command_matched']) is bool)
    for phase in ('setup','area'):
        lane=obs[phase]
        need(type(lane['sequence']) is int and lane['sequence']==m[phase+'_sequence']
             and re.fullmatch('[a-f0-9]{64}',lane['decision']))
    need(m['area_sequence']==m['setup_sequence']+1 and obs['setup']['sent'] is True and
         obs['setup_damage']>0 and math.isfinite(obs['natural_seconds']) and obs['natural_seconds']>0)
    out.update(command_matched=m['command_matched'],area_sequence=m['area_sequence'],
               feeling_seconds=obs['natural_seconds'],setup_damage=obs['setup_damage'])
    hits=m['hits']
    if hits is not None:
        need(m['status']=='observed' and len(hits)==2 and {h['defender'] for h in hits}=={'selected','other'})
        for i,h in enumerate(hits):
            need(h['i']==i and h['unowned_mob'] is True and type(h['critical']) is bool)
            out['hits'].append({k:h[k] for k in ('i','defender','success','damage','critical','lucky','always','shortcut','normal','proc')})
        if m['activation_index'] is not None:
            need(type(m['activation_index']) is int and m['activation_index'] in (0,1))
            out['trigger']=hits[m['activation_index']]['defender']
        if sent is True and m['command_matched'] and issue!='queue-crc':
            out['action_ran']=True
    if issue is not None:
        need(issue in WHY and obs['measured'] is False and m['later_critical'] is None)
        step,expected,actual=WHY[issue]
        out.update(first_failed=step,expected=expected,actual=actual,reason=issue,
                   correction=('Retain natural outcome. No forced proc or further attack.' if issue in
                   ('no-proc','final-proc','later-state','impact','first-threshold','inputs-changed') else
                   'Reconcile the same arm, area acknowledgement and bound server result. No resend.'))
        return out
    need(complete(obs) is True and out['action_ran'] is True and hits is not None)
    a,b=hits
    need(a['normal'] and a['normal'][1]<1000 and a['normal'][0]<99.95 and not a['lucky']
         and a['always']==0 and a['proc'] and a['proc'][1] is True and a['proc'][2]>0
         and b['proc'] is None and b['lucky'] is True and b['always']>0 and a['inputs']==b['inputs']
         and all(h['success'] is True and h['skip'] is None and h['damage']>0 for h in hits)
         and b['critical'] is m['later_critical'] and (not b['critical'] or b['shortcut'] is True))
    if b['critical']:
        out.update(actual='critical',outcome='pass',owner='W1')
    else:
        out.update(actual='noncritical',first_failed='later eligible critical',outcome='fail',
                   owner='C900FLOW',correction='Route this bound counterexample to one game-fix chat for SWG-687.')
    return out
