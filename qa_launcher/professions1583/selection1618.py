"""U1611 private result adapter. No IO or dispatch. No outcome attribution."""
from strike1577 import packet, digest

_FIELDS = {'actor','weapon','command','tangible','overloadApplied',
           'effectiveType','abilityKey','ability'}


def project1618(record, *, authenticate, result1584, **inputs):
    """Studio supplies the original Window-verified receipt, setup and authenticated
    single-action evidence, including unchanged W9 actor, NPC and weapon lifetimes.
    Only the public prerequisite projection is returned.
    """
    d = authenticate(record)
    if type(d) is not dict:
        raise ValueError('unverified-record')
    task,meta,setup,gate,out,burst,gear = (d[k] for k in (
        'task','meta','setup','gate','out','burst','gearRequest'))

    def hold(field, reason, component='receipt'):
        return result1584.project(meta,[dict(component=component,field=field,
            reason=reason,requested=True,observed=None,ok=None)])

    if not (task.get('id')=='Controller-P10-404' and task.get('tester')=='W9'
            and task.get('mode')==out.get('mode')=='medic404' and task.get('kind')=='ordinary'
            and task.get('plan_kind')=='protocol' and task.get('scene')=='tatooine'
            and task.get('scope766')=='C766AUTO' and meta.get('ticket')=='SWG-404'
            and meta.get('build')==task.get('build') and meta.get('attempt')==task.get('attempt')):
        return hold('burst.task','wrong-task')
    if not (meta.get('action') is out.get('attempted') is out.get('sent') is True):
        return hold('burst.sent','original-send-unconfirmed')
    if not (setup.get('status')=='ready' and setup.get('recipe')=='medic404'
            and setup.get('burst')=='me_burst_1' and setup.get('weaponType')==2
            and setup.get('certified') is setup.get('legalNpc') is True
            and gear.get('mode')=='equipped' and gear.get('weaponType')==2
            and setup.get('attempt')==task.get('attempt')
            and setup.get('generation')==task.get('generation')):
        return hold('burst.setup','setup-binding')
    if type(burst) is not dict or burst.get('status')!='ready':
        if type(burst) is dict and burst.get('status')=='hold':
            return hold('burst.receipt',burst.get('reason','producer-unconfirmed'))
        return hold('burst.receipt','producer-unconfirmed')
    for k in ('recipe','actor','weapon','npc','attempt','generation','nonce','request_sha'):
        if not setup.get(k) or burst.get(k)!=setup[k]:
            return hold('burst.'+dict(actor='subject',npc='target').get(k,k)+'Match','receipt-binding')
    seq=gate.get('sequence')
    sh=out.get('setup_sha')
    if not (type(seq) is type(burst.get('sequence')) is type(out.get('burst_sequence')) is int
            and 0x40000000<seq<0x80000000 and seq==out['burst_sequence']==burst['sequence']
            and gate==dict(sequence=seq,attempt=task['attempt'],generation=task['generation'],
                           scope=task['scope'],setup_sha=sh,command='me_burst_1')):
        return hold('burst.gate','sequence-or-command')
    try:
        arm=packet(setup,sh,out['decision'],seq)
    except (KeyError,TypeError,ValueError):
        return hold('burst.arm','missing-arm-binding')
    if burst.get('decision')!=out['decision'] or burst.get('arm_sha')!=digest(arm) or burst.get('setup_sha')!=sh:
        return hold('burst.arm','decision-or-setup')
    if 'selection1611' not in burst:
        return hold('burst.selection1611','successor-field-absent')
    observed=burst['selection1611']
    if observed is not None:
        if type(observed) is not dict or set(observed)!=_FIELDS:
            return hold('burst.selection1611','unexpected-selection-schema')
        observed=dict(observed,attempt=burst['attempt'],generation=burst['generation'])
    bound=dict(meta=meta,setup=setup,gearRequest=gear,
               combatRequest={'command':gate['command']},observed=observed)
    return result1584.project_combat(record,authenticate=lambda source:bound if source is record else None,**inputs)
