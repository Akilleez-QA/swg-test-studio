"""Compile ordinary starter keys from the same pinned inputs as registry.plan."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

if __package__:
    from . import registry
else:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import registry

PROGRESSION = 'abdca190f500dfb43ad1dc90d61681d9c665dfad7a983745786215244adcfece'
STARTERS = 'b6e6e39c8337df93d4b08281cb5059d9adf87e12808a1c636485c119e00446fe'

def require(ok, reason='starter1591-binding'):
    if not ok:
        raise ValueError(reason)

def checked(raw):
    require(hashlib.sha256(raw).hexdigest()==STARTERS,'starter-inventory')
    return json.loads(raw)

def inventory(shared, compiled, progression):
    # catalog uses read_m34 to check both IFFs and unique skills. Keep source
    # order for the outfit vector, never derive it from a profession class.
    rows=registry.catalog(shared,compiled)
    keys=[r['profession'] for r in registry.read(shared,'creation/profession_mods.tab')
          if r['profession'] and r['profession']!='jedi']
    require(len(keys)==len(set(keys))==6,'starter-outfits')
    raw=Path(progression).read_bytes()
    require(hashlib.sha256(raw).hexdigest()==PROGRESSION,'starter-progression')
    data=json.loads(raw)
    require(set(rows)==set(data['templates']),'starter-templates')
    starts={}
    for key,row in rows.items():
        source=data['templates'][key]
        require((source['kind']=='primary')==row['selectable'],'starter-eligibility')
        if not row['selectable']:
            continue
        require(row['templateName']==key and row['strClassName'] and
                sorted(keys)==row['creationKeys'] and row['skills']==source['progression']
                and row['firstSkill']==row['skills'][0] and row['firstSkill'] in data['skills'],
                'starter-conflict')
        starts[key]=[row['strClassName'],row['firstSkill']]
    result=(json.dumps(dict(keys=keys,rows=starts),sort_keys=True,indent=2)+'\n').encode('ascii')
    checked(result)
    return result

def selection(entry, starter_file):
    """Take only a registry.plan result and the generated ordinary1591.json."""
    inv=checked(Path(starter_file).read_bytes())
    key=entry['templateName']
    require(entry['selectable'] is True and key in inv['rows'] and
            entry['creation'] in inv['keys'] and sorted(inv['keys'])==entry['creationKeys']
            and inv['rows'][key]==[entry['strClassName'],entry['firstSkill']]
            and entry['skills'][0]==entry['firstSkill'])
    return [key,entry['creation'],entry['firstSkill']]

def bound(t,plan):
    setup=plan['setup']
    if 'starter1591' not in setup:return None
    require(plan['case']==t['id'] and plan['tester']==t['tester'] and plan['recipe']==t['recipe']
            and plan['actors']==1 and plan['scene']=='tatooine' and plan['scope']=='C766AUTO'
            and plan['fresh'] is plan['ordinary'] is True and 'role' not in t and 'authorization_sha' in t)
    v=setup['starter1591']
    inv=checked(Path(__file__).with_name('ordinary1591.json').read_bytes())
    require(type(v)==list and len(v)==3 and all(type(k)==str and k for k in v)
            and v[0]==setup['profession']==t['profession'] and v[1] in inv['keys']
            and v[1]!='jedi' and v[0] in inv['rows'] and inv['rows'][v[0]][1]==v[2])
    return v.copy()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('shared-datatables','compiled-datatables','progression','output'):
        p.add_argument('--'+key,required=True,type=Path)
    a=p.parse_args()
    result=inventory(a.shared_datatables,a.compiled_datatables,a.progression)
    with a.output.open('xb') as f:
        f.write(result)
    print(hashlib.sha256(result).hexdigest())
