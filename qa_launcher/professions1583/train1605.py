"""Resolve only the U1591 training arguments from the five verified M34 inputs."""
from hashlib import sha256
import json
from pathlib import Path
import re
if __package__:
    from . import registry, m34
else:
    import registry, m34

PROGRESSION='abdca190f500dfb43ad1dc90d61681d9c665dfad7a983745786215244adcfece'
# library/expertise.java isProfAllowedSkill, not a creation or clothing alias.
_TRADER={'trader_0a':'trader_dom','trader_0b':'trader_struct',
         'trader_0c':'trader_mun','trader_0d':'trader_eng'}

def _check(ok,reason):
    if not ok:
        raise ValueError('train1591-'+reason)

def _args(entry,ranks,skills,experts,limit):
    if ranks is None or ranks==[]:
        return None
    _check(type(ranks) is list and 0<len(ranks)<=limit,'plan')
    allowed={entry['strClassName'],'all'}
    if entry['strClassName']=='trader':
        _check(entry['templateName'] in _TRADER,'specialty')
        allowed.add(_TRADER[entry['templateName']])
    trees=entry['expertiseTrees']
    prior,spent,depth=set(),{},{}
    for i,key in enumerate(ranks,1):
        _check(type(key) is str and re.fullmatch(r'expertise_[a-zA-Z0-9_]+',key)
               and key not in prior,f'rank-{i}')
        _check(key in skills and key in experts,f'source-{i}')
        s,x=skills[key],experts[key]
        tree,tier,grid,rank=(int(x[k]) for k in ('TREE','TIER','GRID','RANK'))
        _check(tree in trees and tree>0 and 1<=tier<=5 and grid>0 and rank>0,f'tree-{i}')
        _check(entry['expertiseByName'].get(key)==dict(TREE=tree,COMMANDS=registry.split(s['COMMANDS'])),f'join-{i}')
        _check(x['REQ_PROF'] in allowed,f'prof-{i}')
        # No alternate faction, level, XP, special cost or preclusion path is implemented.
        _check(x['PREREQ_LEVEL']=='1' and x['PREREQ_FACTION']=='',f'restriction-{i}')
        _check(all(s[k]=='0' for k in ('GOD_ONLY','POINTS_REQUIRED','SKILLS_REQUIRED_COUNT',
                                      'JEDI_STATE_REQUIRED','MONEY_REQUIRED','XP_COST'))
               and all(s[k]=='' for k in ('PRECLUSION_SKILLS','SPECIES_REQUIRED','STATS_REQUIRED')),f'preclusion-{i}')
        need=s['SKILLS_REQUIRED']
        _check(need in ('','expertise') or need in prior or need in entry['skills'],f'requires-{i}')
        cell=tree,tier,grid
        _check(rank==depth.get(cell,0)+1,f'order-{i}')
        _check(spent.get(tree,0)>=4*(tier-1),f'tier-{i}')
        prior.add(key)
        depth[cell]=rank
        spent[tree]=spent.get(tree,0)+1
    return 'new String[]{'+','.join(map(json.dumps,ranks))+'},new int[]{'+','.join(map(str,trees))+'}'

def resolve(shared,compiled,progression,requested):
    """Studio supplies the same reviewed request passed to registry.plan. No setters."""
    _check(type(requested) is dict,'request')
    data=Path(progression).read_bytes()
    _check(sha256(data).hexdigest()==PROGRESSION,'progression')
    rows=registry.catalog(shared,compiled)
    entry=registry.plan(rows,requested,progression)
    _check(Path(progression).read_bytes()==data,'progression-drift')
    generated=json.loads(data)
    road=generated['templates'][entry['templateName']]
    _check(road['kind']=='primary' and road['progression']==entry['skills'],'primary')
    spec=requested.get('expertise')
    if spec in (None,{},[]):return None
    if type(spec) is list:spec={'trained':spec}
    _check(type(spec) is dict and not set(spec)-{'trained','ledger','abilities'},'request')
    ranks=spec.get('trained',[])
    _check(type(ranks) is list,'plan')
    skills,experts=m34.read_m34(compiled)
    limit=min(45,sum(row['expertise_points'] for row in generated['levels']))
    args=_args(entry,ranks,{s['NAME']:s for s in skills},{x['NAME']:x for x in experts},limit)
    abilities=spec.get('abilities',[])
    _check(type(abilities) is list and all(type(k) is str and k for k in abilities)
           and len(set(abilities))==len(abilities),'abilities')
    known={cmd for key in ranks for cmd in entry['expertiseByName'][key]['COMMANDS']}
    _check(set(abilities)<=known,'ability-source')
    return args
