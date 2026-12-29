"""Offline only. Studio supplies authenticated job, measured setup and submitted
starter tuple. Hash comparisons join existing receipts, never authorize them.
"""
import hashlib,json,re

def _hash(v):
    return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def _pin(v):
    return type(v)==str and bool(re.fullmatch('[a-f0-9]{64}',v)) and v!='0'*64

def _key(v):
    return type(v)==str and bool(re.fullmatch('[a-zA-Z0-9_]+',v))

def _result(field=None,expected=None,actual=None):
    return dict(ok=field is None,firstMissing=field,expected=expected,actual=actual)

def _check(requested,observed,row):
    if type(requested)!=dict or type(observed)!=dict or type(row)!=dict:
        return _result('identity.input','private mappings','missing')
    template,profession,creation=(row.get(k) for k in ('templateName','strClassName','creation'))
    skills=row.get('skills')
    if not all(map(_key,(template,profession,creation))) or type(skills) not in (tuple,list) or not skills or not _key(skills[0]):
        return _result('catalog','resolved starter row','unresolved')
    if (type(row.get('creationKeys'))!=list or creation not in row['creationKeys']
        or row.get('firstSkill')!=skills[0] or 'startingTemplateName' not in row):
        return _result('catalog.starter','exact registered tuple','unresolved')
    if row.get('selectable') is not True:
        return _result('catalog.selectable','selectable','unsupported')
    for k,v in [('template',template),('creation',creation),('profession',profession)]:
        if k=='profession' and k not in requested:continue
        if requested.get(k)!=v:
            return _result('requested.'+k,v,'missing' if requested.get(k) is None else 'different-key')
    j=observed.get('job')
    if type(j)!=dict or type(j.get('birth'))!=dict:
        return _result('birth','verified fresh creation','missing')
    if type(j.get('bindings'))!=dict or set(j['bindings'])!={'actor'}:
        return _result('birth.role','single actor','unmatched')
    b=dict(j['birth'])
    if b.get('status')!='created' or b.get('roster_confirmed') is not True:
        return _result('birth.roster','created and roster matched','unconfirmed')
    digest=b.pop('creation_receipt_sha',None)
    if (not _pin(digest) or not all(_pin(j.get(k)) for k in ('authorization_sha','member','generation'))
        or type(j.get('serial'))!=int or not re.fullmatch('[a-f0-9]{32}',j.get('attempt',''))
        or b.get('attempt')!=j['attempt'] or b.get('slot')!=j['bindings']['actor'] or not b.get('slot')
        or digest!=_hash([j['authorization_sha'],b,j['member'],j['generation'],j['serial']])):
        return _result('birth.binding','current signed birth','unmatched')
    setup=observed.get('setup')
    if type(setup)!=dict or setup.get('status')!='ready':
        return _result('setup','authenticated ready','unavailable')
    if not all(setup.get(k)==j[k] for k in ('generation','attempt','recipe')):
        return _result('setup.binding','current route','unmatched')
    actor=setup.get('actor')
    if (type(actor)!=str or not re.fullmatch('[1-9][0-9]{0,18}',actor) or not 1<int(actor)<2**63
        or b.get('actor')!='actor_'+_hash(['object',actor])):
        return _result('setup.actor','birth subject','unmatched')
    if (type(b.get('created_ms'))!=int or type(setup.get('observed_ms'))!=int
        or not 0<b['created_ms']<=setup['observed_ms']<j['plan']['expires']*1000):
        return _result('setup.order','birth through expiry','unverified')
    wire=observed.get('starter')
    if type(wire) not in (tuple,list) or len(wire)!=3:
        return _result('starter','actual submitted tuple','unknown')
    for k,expected,actual in zip(('template','creation','skill'),(template,creation,skills[0]),wire):
        if expected!=actual:
            return _result('starter.'+k,expected,'unobserved' if actual is None else 'different-key')
    state=setup.get('profession1583')
    if type(state)!=dict:return _result('profession1583','character readback','unknown')
    for k,expected in [('template',template),('profession',profession)]:
        value=state.get(k)
        if value!=expected:
            return _result('profession1583.'+k,expected,'unknown' if value is None else 'different-key')
    return _result()

def verify(requested,observed,catalog_entry):
    try:return _check(requested,observed,catalog_entry)
    except (KeyError,TypeError,ValueError,OverflowError,RecursionError):
        return _result('identity.schema','authenticated fields','malformed')
