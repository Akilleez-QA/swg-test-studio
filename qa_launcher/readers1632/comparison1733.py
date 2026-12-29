"""One retained Singing Mountain comparison. Pure, private, no ticket verdict."""
from copy import deepcopy
from reference1733 import expected1733


def _text(v):
    return type(v) is str and bool(v.strip())


def _same(a,b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys()==b.keys() and all(_same(a[k],b[k]) for k in a)
    if type(a) is list:
        return len(a)==len(b) and all(_same(x,y) for x,y in zip(a,b))
    return a==b


def _issue(stage,expected,actual):
    return dict(stage=stage,expected=expected,actual=actual)


def _pairs(rows):
    # Only compare the original and alias for the same wearer and table instance.
    groups={}
    for r in rows:
        if r.get('expected') is None:
            continue
        b=r['binding']
        k=(b['instance'],b['session'],b['actor'],b['actorLife'],b['column'],r['expected']['original'])
        groups.setdefault(k,[]).append(r)
    result=[]
    for (instance,session,wearer,life,column,original),group in groups.items():
        out=dict(instance=instance,wearer=wearer,wearerLife=life,column=column,
                 original=original,matched=None,issues=[])
        result.append(out)
        for kind in ('original','alias'):
            candidates=[r for r in group if r['binding']['key']==r['expected'][kind]]
            if len(candidates)!=1:
                out['issues'].append(_issue(kind+' observations',1,len(candidates)))
            else:
                out[kind+'Result']=candidates[0]['matched']
        if not out['issues']:
            flags=[out['originalResult'],out['aliasResult']]
            if None not in flags:
                out['matched']=all(flags)
    return result


def _life(x):
    return type(x) is int and 0<x<2**53


def _oid(x):
    return _text(x) and len(x)<=19 and x.isascii() and x.isdecimal() and x[0]!='0' and 1<int(x)<2**63


def _source(source,role):
    if type(source) is not dict or source.get('role')!=role:
        return False
    sha=source.get('sha256')
    return (_text(source.get('origin')) and source.get('path')=='datatables/appearance/appearance_table.iff' and _text(sha)
            and len(sha)==64 and set(sha)<=set('0123456789abcdef') and sha!='0'*64)


def _cell(row,tables,subject,unique):
    out=dict(binding=None,expected=None,effective=None,origin=None,equipped=None,
             response=None,indicator=None,matched=None,issues=[])
    def hold(stage,expected,actual=None):
        out['issues'].append(_issue(stage,expected,actual))
    stage='binding'
    try:
        b=row['scope']
        if not _same(b['binding'],subject) or not _text(b['action']) or not _text(b['instance']) or b['ordinary'] is not True or b['continuous'] is not True or not (
                _oid(b['actor']) and _oid(b['object']) and b['actor']!=b['object']
                and _life(b['life']) and _life(b['actorLife']) and _text(b['session'])):
            hold(stage,'one bound action and two distinct identities')
            return out
        out['binding']=b
        if not unique:
            hold('action','one observation for action and object lifetime','duplicate')
        stage='reference'
        ref=expected1733(b['key'],b['column'])
        out['expected']=ref
        stage='precedence'
        candidates=[t for t in tables if type(t) is dict and t.get('instance')==b['instance']]
        t=candidates[0] if len(candidates)==1 else {}
        if (t.get('verified') is True and _same(t.get('binding'),subject) and
                type(t.get('server')) is dict and t['server'].get('role') in ('serverdata','shared') and _source(t['server'],t['server']['role']) and
                _source(t.get('client'),'client') and _same(b.get('server'),t['server'])
                and _same(b.get('client'),t['client'])):
            out['effective']=t['server']['role']
        else:
            hold(stage,'one verified matching W6 winner pair',t.get('missing'))
        stage='lineage'
        x=row.get('lineage')
        if _bound(x,b):
            out['origin']=x.get('origin')
            if type(x.get('equipped')) is bool:
                out['equipped']=x['equipped']
            if x.get('issues')!=[] or (out['origin'] or {}).get('kind')!=('crafted' if ref['crafted'] else 'saved') or out['equipped'] is None:
                hold(stage,'verified provenance and settled containment',x.get('issues'))
        else:
            hold(stage,'same W8 actor, object, lives and appearance identity')
        stage='response'
        r=row.get('response')
        e=row.get('equip')
        if (type(r) is dict and type(e) is dict and _same(e.get('scope'),b) and _same(r.get('scope'),b)
                and e.get('request')==b['action'] and r.get('request')==e['request'] and e.get('target')==b['object']
                and e.get('settled') is True and _same(e.get('count'),1)
                and r.get('ordinary') is True
                and (r.get('allowed') is True or r.get('eligibilityDenial') is True)
                and r.get('complete') is True and r.get('sent') is True and r.get('once') is True
                and _text(r.get('evidence')) and type(r.get('allowed')) is bool):
            out['response']=r['allowed']
            out['responseEvidence']=r['evidence']
        else:
            hold(stage,'attributed ordinary server equip response')
        stage='indicator'
        v=row.get('indicator')
        out['indicator']=_indicator(v,b)
        if out['indicator'] is not None:
            out['frame']=v['frame']
        if out['indicator'] is None:
            hold(stage,'W7 rendered eligibility on same object and wearer',
                 v.get('issues') if type(v) is dict else None)
        if not out['issues']:
            out['matched']=True
            for field in ('equipped','response','indicator'):
                if out[field] is not ref['eligible']:
                    out['matched']=False
                    hold(field,ref['eligible'],out[field])
    except (KeyError,TypeError,ValueError,AttributeError):
        hold(stage,'complete scoped input','unavailable or invalid')
    return out


def _bound(x,b):
    return (type(x) is dict and _same(x.get('binding'),b['binding'])
        and all(_same(x.get(k),b[k]) for k in ('session','action'))
        and all(_same(x.get(k),b[k]) for k in (
        'instance','server','client','object','life','actor','actorLife','key','column'))
        and x.get('template')=='object/tangible/wearables/hat/'+b['key']+'.iff')


def _indicator(v,b):
    if _bound(v,b) and v.get('issues')==[] and _text(v.get('frame')) and type(v.get('eligible')) is bool:
        label='object_usability:'+('can_wear_desc' if v['eligible'] else 'can_not_wear_desc')
        if v.get('indicator')==label:
            return v['eligible']


def comparison1733(record,authenticate):
    """Accept only original authenticated inputs. Never interpret empty coverage as success."""
    out=dict(binding=None,tables=[],rows=[],pairs=[],coverage={},issues=[])
    stage='authentication'
    try:
        x=deepcopy(authenticate(record))
        subject=x['binding']
        if not all(_text(subject[k]) for k in ('attempt','build','generation')):
            raise ValueError()
        out['binding']=subject
        stage='comparison'
        tables=x['tables']
        rows=x['rows']
        if type(tables) is not list or type(rows) is not list:
            raise ValueError()
        out['tables']=tables
        if not rows:
            out['issues'].append(_issue('observations','original comparison',0))
        codes=[]
        for row in rows:
            b=row.get('scope',{}) if type(row) is dict else {}
            e=row.get('equip',{}) if type(row) is dict else {}
            if type(b) is not dict:b={}
            if type(e) is not dict:e={}
            codes.append((b.get('instance'),b.get('session'),b.get('object'),b.get('life'),e.get('request'),b.get('action')))
        for row,c in zip(rows,codes):
            unique=sum(1 for k in codes if k[:4]==c[:4] or
                       (k[:2]==c[:2] and (k[4]==c[4] or k[5]==c[5])))==1
            out['rows'].append(_cell(row,tables,subject,unique))
        out['pairs']=_pairs(out['rows'])
        for role in ('serverdata','shared'):
            hits=[t for t in tables if type(t) is dict and _same(t.get('binding'),subject)
                  and t.get('verified') is True and type(t.get('server')) is dict and t['server'].get('role')==role]
            if len(hits)!=1:
                out['issues'].append(_issue(role+' precedence instances',1,len(hits)))
            if len(hits)==1:
                matched=[p for p in out['pairs'] if p['instance']==hits[0]['instance']]
                out['coverage'][role]=dict(observed=len(matched),aligned=sum(p['matched'] is True for p in matched),
                    discrepant=sum(p['matched'] is False for p in matched),unknown=sum(p['matched'] is None for p in matched))
                if not matched:
                    out['issues'].append(_issue(role+' containment and display','original paired observation',0))
        for eligible in (True,False):
            if not any(p['matched'] is not None and expected1733(p['original'],p['column'])['eligible'] is eligible
                       for p in out['pairs']):
                out['issues'].append(_issue('eligible pair' if eligible else 'blocked pair','matched inputs',None))
    except (KeyError,TypeError,ValueError,AttributeError):
        out['issues'].append(_issue(stage,'verified original comparison','invalid or missing input'))
    return out
