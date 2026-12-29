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
