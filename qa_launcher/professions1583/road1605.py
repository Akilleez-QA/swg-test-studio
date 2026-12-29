"""Offline primary progression compiler. No runtime, grants or actor selection."""
from hashlib import sha256
from pathlib import Path
import json
if __package__:
    from . import generate, registry, m34, progression1584 as xp
else:
    import generate, registry, m34, progression1584 as xp

PROGRESSION = 'abdca190f500dfb43ad1dc90d61681d9c665dfad7a983745786215244adcfece'
FRAGMENT = 'fc9acb4cf8eb0187474c73ce81d12c384db24412755d5e102e78500abd3e5c65'

def need(ok, reason):
    if not ok:
        raise ValueError('road-' + reason)

def _inputs(shared, compiled):
    try:
        raw = generate.generate(shared, compiled)
    except OSError as exc:
        raise ValueError("road-input-unavailable") from exc
    need(sha256(raw).hexdigest() == PROGRESSION, 'source')
    data = json.loads(raw)
    catalog = registry.catalog(shared, compiled)
    skills, _ = m34.read_m34(compiled)
    by_name = {r['NAME']: r for r in skills}
    sources = xp.sources(data)
    # Keep only fields omitted by generate and needed to verify a primary road.
    extra = {}
    for key, track in sources.items():
        row = catalog[key]
        need(row['skills'] == track['skills'] and row['levelBased'] == track['levelBased'], 'catalog')
        if track['kind'] != 'primary':
            continue
        for name in track['skills']:
            skill = by_name[name]
            extra[name] = {k: int(skill[k]) for k in (
                'XP_CAP','GOD_ONLY','POINTS_REQUIRED','APPRENTICESHIPS_REQUIRED','JEDI_STATE_REQUIRED')}
            extra[name].update({k: skill[k] for k in ('SPECIES_REQUIRED','MISSIONS_REQUIRED','STATS_REQUIRED')})
    return catalog, sources, data['levels'], extra

def _resolve(inputs, requested):
    catalog, sources, levels, extra = inputs
    need(type(requested) is dict and set(requested) <= {
        'template','profession','creation','tracks','progression','expertise','equipment'}, 'request')
    entry = registry.resolve(catalog, requested)
    need(not entry['tracks'], 'parallel')
    entry = xp.bind(entry, [], sources)
    key = entry['templateName']
    t = entry['progressionSources'][key]
    need(t['kind']=='primary' and t['levelBased'] and len(t['xpTypes'])==1, 'route')
    pool, = t['xpTypes']
    native = {'trader':'crafting','entertainer':'entertainer'}.get(entry['strClassName'],'combat_general')
    need(pool == native, 'pool')
    spec = requested.get('progression')
    need(type(spec) is dict and set(spec)=={key}, 'request')
    q = spec[key]
    need(type(q) is dict and 'level' in q and set(q) <= {'level','maxLevel','xpType','rank','skills'}, 'request')
    level = q['level']
    high = q.get('maxLevel', level)
    need(type(level) is type(high) is int and 1 <= level <= high <= min(90,len(levels))
         and levels[level-1]['level']==level and levels[high-1]['level']==high, 'level')
    need(q.get('xpType',pool)==pool, 'pool')
    target = levels[level-1]['xp_required']
    path = t['skills']
    spent = 0
    learned = []
    seal_fields = []
    for i,name in enumerate(path):
        skill, limits = t['requirements'][name], extra[name]
        cost, cap = skill['cost'], limits['XP_CAP']
        need(skill['xpType']==pool and cost>0 and cap>=0 and not skill['count']
             and not skill['excludes'] and skill['requires']==path[max(0,i-1):i]
             and not any(v for k,v in limits.items() if k!='XP_CAP'), 'restrictions')
        seal_fields.extend((name,cost,cap))
        spent += cost
        if spent <= target:
            learned.append(name)
            remainder, bound = target-spent, cap
    need(learned and 0 <= remainder <= bound, 'target')
    rank, keys = q.get('rank',0), q.get('skills',[])
    need(type(rank) is int and 0 <= rank <= len(learned) and type(keys) is list
         and all(k in learned for k in keys) and len(set(keys))==len(keys), 'skills')
    return (key,list(path),pool,level,high), [key,pool,level,high,target,*seal_fields]

def resolve(shared, compiled, requested):
    """Return only the original W4 p1591Road trailing arguments."""
    return _resolve(_inputs(shared,compiled), requested)[0]

def specialize(shared, compiled, requested, tester, recipe):
    """Re-resolve from the pinned inputs. Never accept a caller-supplied road or seal."""
    args, fields = _resolve(_inputs(shared,compiled), requested)
    template, _, pool, level, high = args
    need((tester,recipe,template,pool,level,high)==
         ('W9','medic404','medic_1a','combat_general',40,43), 'unbound')
    seal = sha256('|'.join(map(str,[tester,recipe,*fields])).encode('ascii')).hexdigest()
    source = Path(__file__).with_name('road1591.in').read_bytes()
    need(sha256(source).hexdigest()==FRAGMENT and source.count(b'@PIN@')==1, 'fragment')
    return source.decode('utf8').replace('@PIN@',seal)
