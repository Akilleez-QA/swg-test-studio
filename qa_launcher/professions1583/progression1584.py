"""Offline source join and read-only profession1583 prerequisite checks."""

PINS = {
    'skill_template/skill_template.tab':'abbcad9f24d07371d792f5c1999bc634bb9e4a05401bccd1c61d55243415654a',
    'skill/skills.iff':'53eda19441bb4c504ed75b450d3bf9eab43d29cef1c04e5b9cbe023bf7daecca',
    'player/player_level.tab':'7d72682a3a1d79fbde402a9423f9106c997c1a3d49b538bf66e016015b586aaa',
}
def _split(s):
    return [k.strip() for k in s.split(',') if k.strip()]

def sources(crosswalk):
    """Private trusted W5 crosswalk after Studio authenticates original bytes."""
    for path,pin in PINS.items():
        if crosswalk['sources'][('data/' if path.endswith('.iff') else '')+'sku.0/sys.shared/compiled/game/datatables/'+path]['sha256']!=pin:
            raise ValueError('source-pin')
    levels=crosswalk['levels']
    by_name=crosswalk['skills']
    out={}
    for key,t in crosswalk['templates'].items():
        if t['kind'] not in ('primary','parallel'):
            continue
        path=t['progression']
        if not path or key!=t['template'] or len(set(path))!=len(path):
            raise ValueError('ambiguous-path')
        rows=[by_name[k] for k in path]
        currencies=sorted({x['XP_TYPE'] for x in rows if x['XP_TYPE']})
        out[key]=dict(templateName=key,skills=path,levelBased=t['levelBased'],kind=t['kind'],
            xpTypes=currencies,levels=[int(x['level']) for x in levels],
            requirements={k:dict(cost=x['XP_COST'],xpType=x['XP_TYPE'],
                requires=_split(x['SKILLS_REQUIRED']),count=x['SKILLS_REQUIRED_COUNT'],
                excludes=_split(x['PRECLUSION_SKILLS'])) for k,x in zip(path,rows)})
    known=sorted({k for row in out.values() for k in row['xpTypes']})
    for row in out.values():
        row['knownTypes']=known
    return out

def bind(entry, tracks, source):
    """Augment only Studio-resolved rows. tracks is an iterable of actual catalog entries."""
    tracks=list(tracks)
    if (entry.get('selectable') is not True or not entry.get('strClassName')
        or entry.get('tracks',[])!=[r['templateName'] for r in tracks]
        or any(r.get('strClassName') for r in tracks)):
        raise ValueError('unresolved-route')
    selected={}
    for r in [entry,*tracks]:
        key=r['templateName']
        s=source[key]
        if s['kind']!=('primary' if r is entry else 'parallel') or key in selected or list(r['skills'])!=s['skills'] or r['levelBased']!=s['levelBased']:
            raise ValueError('catalog-conflict')
        selected[key]=s
    if sum(r['xpTypes']==['space_combat_general'] for r in selected.values())>1:
        raise ValueError('pilot-conflict')
    return dict(entry,progressionSources=selected)

def _num(v):
    return type(v) is int and 0<=v<=2147483647

def verify(requested, observed, catalog_entry):
    """Return ordered W10 checks, no world calls or effect verdicts."""
    checks=[]
    def result():
        first=next((c for c in checks if c['ok'] is not True),None)
        return dict(ok=not first,checks=checks,firstMissing=first,effects=[])
    def add(field,ok,want,got,reason):
        checks.append(dict(component='progression',field=field,ok=ok,requested=want,
                           observed=got,reason='verified' if ok else reason))
    def stop(field,reason):
        add(field,None,None,None,reason)
        return result()
    if 'progression' not in requested:
        return result()
    plan=requested['progression']
    if type(plan) is not dict or not plan:
        return stop('progression','invalid-request')
    main=catalog_entry.get('templateName')
    tracks=requested.get('tracks',[])
    src=catalog_entry.get('progressionSources',{})
    if (type(tracks) is not list or any(type(k) is not str for k in tracks) or
        len(set([main,*tracks]))!=1+len(tracks) or requested.get('template')!=main or tracks!=catalog_entry.get('tracks',[]) or
        not set(plan)<=set([main,*tracks]) or not set(plan)<=set(src)):
        return stop('template','unresolved-path')
    p=observed.get('progression') if type(observed) is dict else None
    after=p.get('after') if type(p) is dict else None
    for key,q in plan.items():
        s=src[key]
        path=s['skills']
        req=s['requirements']
        types=s['xpTypes']
        if type(q) is not dict or not q or set(q)-{'level','maxLevel','rank','skills','xpType','xp','bank'}:
            return stop(key,'invalid-request')
        o=after.get(key) if type(after) is dict else None
        if type(o) is not dict:
            return stop(key+'.after','missing-after')
        def numeric(k,lo,hi):
            v=o.get(k)
            ok=lo<=v<=hi if _num(v) else None
            add(key+'.'+k,ok,lo,v if _num(v) else None,
                'missing-value' if ok is None else 'out-of-range')
        if 'level' in q or 'maxLevel' in q:
            low=q.get('level')
            high=q.get('maxLevel',low)
            if (key!=main or not s['levelBased'] or not _num(low) or not _num(high)
                or low not in s['levels'] or high not in s['levels'] or low>high):
                return stop(key+'.level','unsupported-level')
            numeric('level',low,high)
            if high!=low:
                v=o.get('level')
                add(key+'.maxLevel',v<=high if _num(v) else None,high,v if _num(v) else None,'level-bound')
        if {'xpType','bank','xp'} & q.keys():
            if len(types)!=1 or q.get('xpType')!=types[0]:
                return stop(key+'.xpType','unresolved-xp-type')
            currency=o.get('xpType')
            known=currency in types if type(currency) is str else None
            add(key+'.xpType',known,types[0],currency if currency in s['knownTypes'] else None,
                'missing-type' if known is None else 'wrong-xp-type')
            if not known:
                continue
            for k in ('bank','xp'):
                if k not in q:
                    continue
                if not _num(q[k]):
                    return stop(key+'.'+k,'invalid-request')
                numeric(k,q[k],q[k])
        if not {'rank','skills','xp'} & q.keys():
            continue
        names=q.get('skills',[])
        rank=q.get('rank',0)
        if (not _num(rank) or rank>len(path) or type(names) is not list or
            any(k not in path for k in names) or len(names)!=len(set(names)) or
            ('skills' in q and not names)):
            return stop(key+'.skills','invalid-request')
        actual=o.get('skills')
        if type(actual) is not list:
            return stop(key+'.skills','missing-skills')
        if actual!=[k for k in path if k in actual]:
            return stop(key+'.skills','invalid-ordered-path')
        learned=set(actual)
        for skill in actual:
            r=req[skill]
            needed=set(r['requires'])
            count=r['count'] or len(needed)
            if len(needed&learned)<count:
                return stop(key+'.skills','prerequisite-unverified' if needed-set(path) else 'missing-prerequisite')
            if r['excludes']:
                excluded=o.get('preclusions')
                for alt in r['excludes']:
                    present=excluded.get(alt) if type(excluded) is dict else None
                    if type(present) is not bool:
                        return stop(key+'.preclusions.'+alt,'missing-exclusion')
                    if present:
                        add(key+'.preclusions.'+alt,False,False,True,'preclusion')
                        return result()
            if learned.intersection(r['excludes']):
                return stop(key+'.skills','preclusion')
        if 'rank' in q:
            add(key+'.rank',len(actual)>=rank,rank,len(actual),'insufficient-rank')
        for k in names:
            add(key+'.skills.'+k,k in learned,True,k in learned,'missing-skill')
        if 'xp' in q:
            if key!=main or not s['levelBased'] or len(types)!=1:
                return stop(key+'.xp','unsupported-total')
            if not _num(o.get('bank')):
                return stop(key+'.bank','missing-balance')
            expected=o['bank']+sum(req[k]['cost'] for k in learned)
            total=o.get('xp')
            add(key+'.xpConsistency',total==expected if _num(total) else None,expected,
                total if _num(total) else None,'cost-balance-mismatch')
    return result()
