"""Compile signed Studio setup conditions from a matching SWG-Source data export."""
from pathlib import Path
import csv, hashlib, io, json
from collections import Counter

PINS={
 'skill/skills.tab':'dea66fd6f0e6e9dd71fc500f0efc053abd65ce5ca9efa490e1ea371de87d829c',
 'skill_template/skill_template.tab':'abbcad9f24d07371d792f5c1999bc634bb9e4a05401bccd1c61d55243415654a',
 'creation/profession_mods.tab':'e62ddba12e36918314fab48cf5b27ce9b8f5ef04fb82afb01049b940e792a111',
 'expertise/expertise.tab':'156a718d7cd5d7ce1a44319b49d1aaa74b6980a55f4da8c80d375130916f699b'}
def require(value, reason):
    if not value:raise ValueError(reason)

def read(root,path):
    raw=(Path(root)/path).read_bytes()
    require(hashlib.sha256(raw).hexdigest()==PINS[path],'source-'+path)
    rows=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')), delimiter='\t')
    next(rows)
    return list(rows)

def split(text):
    return [part.strip() for part in (text or '').split(',') if part.strip()]

def catalog(shared_datatables_path,compiled_datatables):
    if __package__:
        from .m34 import read_m34
    else:
        from m34 import read_m34
    skills,expertise=read_m34(compiled_datatables)
    templates,mods=(read(shared_datatables_path,p) for p in ('skill_template/skill_template.tab','creation/profession_mods.tab'))
    count=Counter(x['NAME'] for x in skills)
    skill={x['NAME']:x for x in skills if count[x['NAME']]==1}
    experts={x['NAME']:dict(TREE=int(x['TREE'] or 1),COMMANDS=split(skill[x['NAME']]['COMMANDS']))
        for x in expertise if x['NAME'] in skill}
    rows={}
    for r in templates:
        key=r['templateName']
        require(key and key not in rows,'duplicate-template')
        path=split(r['template'])
        require(path and all(k in skill for k in path),'missing-or-ambiguous-skill')
        trees=[int(k) for k in split(r.get('expertiseTrees'))]
        rows[key]=dict(templateName=key,startingTemplateName=r['startingTemplateName'] or None,
            strClassName=r['strClassName'] or None,skills=path,firstSkill=path[0],
            levelBased=r['levelBased']=='1',expertiseTrees=trees,
            expertiseByName={n:v for n,v in experts.items() if v['TREE'] in trees},
            skillByName={n:{k:skill[n][k] for k in ('XP_TYPE','XP_COST','COMMANDS')} for n in path},
            creationKeys=sorted(x['profession'] for x in mods if x['profession'] and x['profession']!='jedi'),
            selectable=bool(r['startingTemplateName'] or (r['strClassName']=='trader' and trees)))
    return rows

def resolve(catalog,requested):
    key=requested.get('template')
    require(type(key) is str and key in catalog,'template-exact-required')
    r=catalog[key]
    require(r['selectable'] and r['strClassName'],'not-a-ground-start')
    require(requested.get('profession',r['strClassName'])==r['strClassName'],'profession-mismatch')
    creation=requested.get('creation')
    require(creation in r['creationKeys'],'creation-key')
    tracks=requested.get('tracks',[])
    require(type(tracks) is list and all(type(x) is str and x in catalog and not catalog[x]['strClassName'] for x in tracks)
            and len(set(tracks))==len(tracks),'invalid-track')
    require(sum(x.startswith('space_pilot_') for x in tracks)<=1,'pilot-conflict')
    return dict(r,creation=creation,tracks=tracks)


def plan(rows,requested,crosswalk):
    if __package__:
        from . import progression1584 as xp
    else:
        import progression1584 as xp
    entry=resolve(rows,requested)
    data=Path(crosswalk).read_bytes()
    require(hashlib.sha256(data).hexdigest() in ('abdca190f500dfb43ad1dc90d61681d9c665dfad7a983745786215244adcfece','7e5df22ad5f63f7db920ae705bb990c34b6ddec007c34759c2757d642bf18a7d'),'progression-source')
    entry=xp.bind(entry,[rows[k] for k in entry['tracks']],xp.sources(json.loads(data)))
    require(set(requested)<=set('template profession creation tracks progression expertise equipment'.split()),'unmapped-condition')
    require(all(k in requested.get('progression',{}) for k in entry['tracks']),'unmeasured-track')
    return entry
