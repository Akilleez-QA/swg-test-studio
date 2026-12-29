"""Pure projection for authenticated C1583 launcher results. No access or test authority."""
import re
import math

_MISSING=object()
_ROUTES={
 'source':('Studio/W5','resolve the exact templateName and creation key against the matched source indexes'),
 'creation':('Studio/W8','match the submitted starter tuple and confirmed birth to the original job'),
 'identity':('Studio/W8','compare the actual skill template and unique class row with the selected source route'),
 'progression':('Studio/W2','bind the requested track to its XP authority and compare the actual rank, XP or level at the indicated stage'),
 'expertise':('Studio/W3','reconcile the first missing trained rank or grant with the measured earned, allocated and free points'),
 'combat':('Studio/W3','bind the original selected command and ability to the same verified current item and measured effective weapon type'),
 'equipment':('Studio/W6','verify the requested slot against the same equipped object, parent, certification and requested active-weapon state'),
 'receipt':('Studio/W1','recover the authenticated original setup field and its stage before attributing an outcome'),
 'access':('Studio/W1','restore the approved launcher context and reconcile the original attempt before any action'),
 'harness':('Studio/W1','match the first stopped operator stage against its original request and receipt'),
 'effect':('Studio/W1','link the measured effect to the original action and verified setup'),
}
_KEY=re.compile(r'[a-zA-Z][a-zA-Z0-9_.:\[\]-]{0,95}')
_PRIVATE=re.compile(r'(^|[.\[\]:_-])(actor|owner|account|username|profile|nonce|parent|slotitem|objectid|password|secret|token|request_sha|scope|characterid|stationid|npcid|targetid)([.\[\]:_-]|$)',re.I)
def _key(v):
 return type(v) is str and _KEY.fullmatch(v) and not _PRIVATE.search(v) and not re.search('[0-9a-fA-F]{32}|[0-9]{12}|actorId|characterId|accountId|subjectId|itemId',v,re.I)

def _value(d,k,public):
 v=d.get(k,_MISSING)
 if v is _MISSING:return {'state':'absent'}
 if v is None:return {'state':'unknown'}
 if public:
  if type(v) is list and len(v)==2 and all(type(n) is int and abs(n)<2**53 for n in v):
   return dict(state='present',value=list(v))
  if v in ('same-actor','bound-actor','same-item','distinct-bound-item'):
   return dict(state='present',value=v)
  if type(v) is bool or type(v) is int and abs(v)<2**53 or type(v) is float and math.isfinite(v) and abs(v)<2**53:
   return dict(state='present',value=v)
  if type(v) is str and (_key(v) or re.fullmatch(r'object/[a-zA-Z0-9_/]{1,150}\.iff',v)):
   return dict(state='present',value=v)
 return {'state':'withheld'}

def _row(x,effect=False):
 c=x.get('component')
 if type(c) is not str or c not in _ROUTES or (c=='effect' and not effect):raise ValueError('component')
 field=x.get('field')
 public=_key(field)
 ok=x.get('ok')
 if type(ok) is not bool and ok is not None:raise ValueError('condition')
 a,b=_value(x,'requested',public),_value(x,'observed',public)
 reason=x.get('reason')
 # Component verifiers own legal ranges and multi-field predicates.
 if ok is True and (b['state']!='present' or a['state']=='withheld'):
  ok=None
 if not public:ok=None; reason=None
 if ok is True:status='verified'
 elif ok is None or b['state']!='present':status='unknown'
 else:status='mismatch'
 return dict(component=c,field=field if public else 'private-binding',requested=a,observed=b,
             status=status,reason=reason if _key(reason) else (None if ok is True else status))

def _fix(row,setup,effect=False):
 if effect and not setup:
  return dict(owner='Studio/W1',correction='Preserve this observation separately until the original prerequisites are verified.')
 if effect and row['status']=='mismatch':
  return dict(owner='W1',correction='Confirm attribution of '+row['field']+' and route a demonstrated discrepancy once to its C900FLOW owner.')
 owner,how=_ROUTES['effect' if effect else row['component']]
 if row['status']=='unknown':
  how='capture the missing or inconclusive readback and '+how
 return dict(owner=owner,correction='For '+row['field']+', '+how+' on the same proof.')

def project(meta,checks,effects=()):
 """Only public semantic scalars from actual component verifiers. Ordered arrays,
 one projection per subject. Do not supply a raw setup, actor or arbitrary text."""
 return _project(meta,checks,effects,False)


def _project(meta,checks,effects,combat_bound):
 if type(meta.get('ticket')) is not str or not re.fullmatch('SWG-[1-9][0-9]{0,7}',meta['ticket']):raise ValueError('ticket')
 for k,width in [('attempt',32),('build',64),('evidence',64)]:
  if type(meta.get(k)) is not str or not re.fullmatch('[0-9a-f]{%d}'%width,meta[k]) or not int(meta[k],16):raise ValueError(k)
 out={k:meta[k] for k in ('ticket','attempt','build','evidence')}
 for k,t in [('action',bool),('setup_ms',int),('gameplay_ms',int)]:
  v=meta.get(k)
  if v is not None and (type(v) is not t or (t is int and not 0<=v<2**53)):raise ValueError(k)
  out[k]=v
 if out['action'] is False and out['gameplay_ms'] not in (None,0):raise ValueError('gameplay_ms')
 if type(checks) not in (list,tuple) or type(effects) not in (list,tuple) or len(checks)>64 or len(effects)>32:
  raise ValueError('projection bounds')
 rows=[_row(r) for r in checks]
 # Only project_combat has the private same-weapon evidence.
 if not combat_bound and any(r['component']=='combat' and r['status']=='verified' for r in rows):
  raise ValueError('combat-binding')
 if not rows:rows=[_row(dict(component='receipt',field='profession1583',reason='missing-checks'))]
 first=next((r for r in rows if r['status']!='verified'),None)
 out.update(setup='verified' if first is None else 'unverified',checked=len(checks),
            first=None if first is None else dict(first,**_fix(first,False)),effects=[])
 for item in effects:
  row=_row(item,True)
  if row['status']!='verified':row.update(_fix(row,first is None,True))
  out['effects'].append(row)
 return out

def components(meta,required,results):
 """Ordered requested names and already verified module results.
 Pass W3 as expertise1584.project(result). Missing required results stop setup.
 """
 if (type(required) not in (list,tuple) or len(required)>4 or 'identity' not in required or
     any(k not in ('identity','progression','expertise','equipment') for k in required)
     or len(set(required))!=len(required)):
  raise ValueError('required')
 checks,effects=[],[]
 for name in required:
  r=results.get(name)
  rows,post=[],[]
  if name=='identity' and isinstance(r,dict):
   field=r.get('firstMissing')
   if r.get('ok') is True and 'firstMissing' in r and field is None:
    rows=[dict(component=name,field='identity.verified',ok=True,requested=True,observed=True)]
   elif field and r.get('ok') is False:
    if field=='setup.actor':field='setup.subjectMatch'
    label=r.get('expected')
    rows=[dict(component=name,field=field,ok=False,reason='identity-binding',
               requested=label.replace(' ','-') if type(label) is str else label)]
    if 'actual' in r:rows[0]['observed']=r['actual']
  elif name=='expertise' and type(r) is tuple and len(r)==2:
   rows,post=r
  elif name in ('progression','equipment') and isinstance(r,dict):
   rows,post=r.get('checks',[]),r.get('effects',[])
   if r.get('ok') is not True and all(x.get('ok') is True for x in rows):rows=[]
  if len(rows)+len(checks)>64 or len(effects)+len(post)>32:raise ValueError('projection bounds')
  if any(x.get('component')!=name for group in (rows,post) for x in group):
   raise ValueError('component binding')
  checks.extend(rows or [dict(component=name,field=name+'.result',reason='missing-result')])
  effects.extend(post)
 return project(meta,checks,effects)


def project_combat(record, *, authenticate, weapons, players, certificates,
                   catalog, gear1597, combat1597):
    """One approved ordinary action. Studio authenticates and binds the plan,
    W8 subject, lease, setup, selected action, metadata and source pins.
    Inputs are private. This returns prerequisites only, never an action result.
    """
    data = authenticate(record)
    if type(data) is not dict:
        raise ValueError('unverified-record')
    meta = data['meta']
    setup = data.get('setup')
    request = data.get('gearRequest')
    action = data.get('combatRequest')
    actual = data.get('observed')
    checks = []

    def stop(field, seen=_MISSING, component='combat', expected=True):
        row = dict(component=component, field=field, requested=expected,
                   ok=False if seen is not _MISSING and seen is not None else None,
                   reason='combat-binding')
        if seen is not _MISSING:
            row['observed'] = seen
        return project(meta, checks+[row])

    if 'stop' in data and data['stop'] is not None:
        first = data['stop']
        if type(first) is not dict or first.get('ok') is True:
            raise ValueError('invalid-stop')
        return project(meta,[first])
    if type(setup) is not dict or setup.get('status') != 'ready':
        state = setup.get('status',_MISSING) if type(setup) is dict else data.get('setup',_MISSING)
        return stop('setup.ready',state if state is _MISSING or state is None else False,'receipt')
    if setup.get('attempt') != meta.get('attempt'):
        return stop('setup.attemptMatch', False, 'receipt')
    if type(request) is not dict or request.get('mode') not in ('equipped','default'):
        return stop('equipment.activeMode', request.get('mode',_MISSING)
                    if type(request) is dict else _MISSING, 'equipment','equipped-or-default')

    def same_inputs(q, receipt, db, chars, cert):
        return (q is request and receipt is setup and db is weapons
                and chars is players and cert is certificates)

    gear = gear1597.verify_delivery(request, setup, weapons, players, certificates,
                                    authenticate=same_inputs)
    if gear.get('status') != 'verified' or gear.get('ok') is not True or gear.get('gearVerified') is not True:
        failed = [dict(x) for x in gear.get('checks',[]) if x.get('ok') is not True]
        if failed:
            # Never surface malformed numeric object identifiers in a public row.
            for row in failed:
                if (row['field'].split('.')[-1] in ('subject','item','boundItem','container',
                       'position','right','left','currentWeapon','defaultWeapon','bag','bagOwner')
                        and type(row.get('observed')) is int and row['observed'] != 0):
                    row['observed'] = 'invalid-id'
            return project(meta, failed)
        return stop('equipment.gearVerified',gear.get('gearVerified',_MISSING),'equipment')

    if type(actual) is not dict:
        return stop('combat.selection', None if 'observed' in data else _MISSING)
    selected = setup['profession1583']['gear1597']
    command = action.get('command') if type(action) is dict else None
    for key, expected, field in (
        ('attempt',meta.get('attempt'),'attemptMatch'),
        ('generation',setup.get('generation'),'generationMatch'),
        ('actor',setup.get('actor'),'subjectMatch'),
        ('weapon',selected.get('boundItem'),'weaponMatch'),
        ('command',command,'commandMatch')):
        if type(expected) is not str or not expected:
            return stop('setup.'+field,None,'receipt')
        if key not in actual:
            return stop('combat.'+field)
        if actual[key] != expected:
            return stop('combat.'+field,None if actual[key] is None else False)
    # W6 has verified the current weapon and exact slot on the authenticated
    # after sample. Only join facts AFTER independent selection ID matching.
    # Before may contain another weapon, or no weapon. Never use it as fallback.
    context = setup['profession1583']['context']
    if 'before' not in context:
        return stop('context.before',component='receipt')
    weapon = context['after']['combat']['weapon']
    if weapon['id'] != actual['weapon']:
        return stop('combat.weaponMatch',False)
    actual = dict(actual)
    for key,source in (('weaponType','type'),('weaponValid','weaponValid'),
                       ('atmospheric','atmospheric')):
        measured = weapon[source]
        if key in actual and (type(actual[key]) is not type(measured) or actual[key] != measured):
            value = actual[key]
            if value is not None and type(value) not in (int,bool):
                value = 'invalid-type'
            return stop('combat.'+key,value,expected=measured)
        actual[key] = measured

    # Never import a caller assertion of equipment eligibility.
    result = combat1597.verify(action,dict(actual,gearVerified=gear['gearVerified']),weapons,catalog)
    rows = result.get('checks',[])
    if (result.get('status') != 'verified' or result.get('ok') is not True
            or not rows or any(r.get('ok') is not True for r in rows)):
        failed = [dict(x) for x in rows if x.get('ok') is not True]
        if not failed:
            return stop('combat.verification')
        row = failed[0]
        name = row['field']
        source = {'ability-key':'abilityKey','effective-type':'effectiveType',
                  'overload-branch':'overloadApplied','current-fallback':'currentFallback',
                  'ordinary-branch':'tangible'}.get(name,name)
        if source in ('abilityKey','effectiveType','overloadApplied','currentFallback',
                      'tangible','weaponValid','atmospheric','ability'):
            if source not in actual:
                row.pop('observed',None)
            elif source=='abilityKey' and actual[source] is not None:
                row['observed']='different-key'
            elif type(actual[source]) in (bool,int):
                row['observed']=actual[source]
        return project(meta,failed)
    checks.extend(gear['checks'])
    checks.extend(rows)
    return _project(meta,checks,(),True)
