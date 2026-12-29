"""SWG-930/932. Resolve an inert plan and match authenticated Medic observations."""
import csv
from hashlib import sha256
import json
from pathlib import Path
if __package__:
    from . import plan1607, m34, registry
else:
    import plan1607, m34, registry

MOD = 'fast_attack_line_me_heal'
MEDIC = 'medic_1a'
AMP = 'me_bacta_ampule_'
GRE = 'me_bacta_grenade_'

def need(value, reason):
    if not value:
        raise ValueError('medic1711-' + reason)

def table(path, pin):
    raw = Path(path).read_bytes()
    need(sha256(raw).hexdigest() == pin, Path(path).name)
    rows = csv.DictReader(raw.decode('latin1').splitlines(), delimiter='\t')
    next(rows)
    return list(rows)

def resolve(shared, compiled, progression, starter, characters, player, master_dir, series):
    master = table(Path(master_dir)/'master_item.tab','26d2d227c23e8dea5386c9f16751612503926e1a4dd4dd30f8506c0cb4907de5')
    stats = table(Path(master_dir)/'item_stats.tab','3e35cb0c5b3e443a07fab9435433863a7d72cae2b1aa050fded7e4408a5b0f9f')
    upgrades = table(series,'62eea4ff5759386bbe2fc17c7b07aefa64a5fb66cdce3849d46c2d229e317b04')
    items = {}
    for row in stats:
        if not any(k.startswith(MOD+'=') and int(k.split('=')[1])>0 for k in registry.split(row['skill_mods'])):
            continue
        key = row['name']
        item, = [x for x in master if x['name']==key]
        need(item['required_skill']=='medic' and key not in items,'gear')
        items[key] = (item['template_name'],int(item['required_level']))
    need(bool(items),'no-source')
    low = min(level for _,level in items.values())
    def ranks(line,n):
        return ['expertise_me_'+line+'_'+str(i+1) for i in range(n)]
    trained = (ranks('heal_damage',4)+ranks('hot_duration',4)+ranks('heal_action',3)
               +ranks('enhance_duration',3)+ranks('serotonin_boost',1)
               +ranks('vital_action',1)+ranks('bacta_grenade',1))
    request = dict(template=MEDIC, profession='medic', creation='science_medic',
                   progression={MEDIC:dict(level=low,maxLevel=90,xpType='combat_general')},
                   expertise=dict(trained=trained,abilities=[GRE+'1']))
    plan = plan1607.resolve(shared,compiled,progression,starter,characters,request,player)
    raw = Path(progression).read_bytes()
    need(sha256(raw).hexdigest()==plan1607.train1605.PROGRESSION,'curve')
    curve = json.loads(raw)
    levels = curve['levels']
    grants = {}
    rows,_ = m34.read_m34(compiled)
    road = plan['road'][1]
    for row in rows:
        if row['NAME'] in road:
            for cmd in registry.split(row['COMMANDS']):
                if cmd.startswith(AMP):
                    need(cmd not in grants,'duplicate-command')
                    grants[cmd] = row['NAME']
    series_map = {GRE+'1':0}  # Base only after verified expertise, no upgrade threshold.
    for row in upgrades:
        if row['baseCommandName']==GRE+'1':
            series_map[row['commandName']] = int(row['level'])
    need(set(grants)=={AMP+str(i) for i in range(1,7)} and
         set(series_map)=={GRE+str(i) for i in range(1,6)},'rank-data')
    costs = [curve['skills'][k]['XP_COST'] for k in road]
    starts = {r['level']:r['xp_required'] for r in levels if low<=r['level']<=90}
    return dict(plan=plan, costs=costs, starts=starts, gear=items, ampule=grants, grenade=series_map,
                points={r['level']:sum(x['expertise_points'] for x in levels if x['level']<=r['level'])
                        for r in levels if low<=r['level']<=90})

def inspect(profile, job, receipt, verify):
    """Studio authenticates the complete original same-life settlement and gear facts."""
    out = {'issue':None}
    if not callable(verify) or verify(job,receipt) is not True:
        return {'issue':'unverified'}
    try:
        need(receipt['binding']==job and all(type(job[k]) is str and job[k].strip()
             for k in ('attempt','generation','build','medic','ally','request_sha')) and
             job['medic']!=job['ally'] and all(type(job[k]) is int and job[k]>0
             for k in ('medicLife','allyLife')),'binding')
        for k in ('ordinary','fresh','exclusive','current','complete','featuresVerified','roadVerified','seriesVerified'):
            need(receipt[k] is True,k)
        plan = profile['plan']
        need(receipt['setup']==plan['setup'],'starter')
        level = receipt['level']
        need(type(level) is int and level in profile['points'],'level')
        need(receipt['root'] is True,'expertise-root')
        trained = plan['requested']['expertise']['trained']
        need(receipt['trained']==trained,'training-prefix')
        earned = profile['points'][level]
        for k,n in [('earned',earned),('allocated',len(trained)),('free',earned-len(trained))]:
            need(type(receipt[k]) is int and receipt[k]==n,k)
        path, skills = plan['road'][1],receipt['primary']
        need(type(skills) is list and skills and skills==path[:len(skills)],'primary')
        xp = receipt['xp']
        need(receipt['xpType']=='combat_general' and type(xp) is int and
             profile['starts'][level]<=xp and (level==90 or xp<profile['starts'][level+1]),'level-xp')
        need(type(receipt['bank']) is int and receipt['bank']>=0 and
             xp==receipt['bank']+sum(profile['costs'][:len(skills)]),'bank')
        for k in ('listed','hasCommand'):
            commands = receipt[k]
            need(type(commands) is list and all(type(c) is str for c in commands)
                 and len(set(commands))==len(commands),k)
        for key,prefix,eligible in (
            ('ampule',AMP,{cmd for cmd,skill in profile['ampule'].items() if skill in skills}),
            ('grenade',GRE,{cmd for cmd,minimum in profile['grenade'].items() if level>=minimum})):
            listed,known = [{c for c in receipt[k] if c.startswith(prefix)} for k in ('listed','hasCommand')]
            need(listed==known and listed<=eligible,key+'-rank-conflict')
            need(bool(listed),key+'-missing-after-learning')
            out[key] = max(listed,key=lambda c:int(c[len(prefix):]))
        gear = receipt['piece']
        template,minimum = profile['gear'].get(gear['key'],(None,None))
        need(template and template==gear['template'] and level>=minimum and gear['owner']==job['medic']
             and gear['regularEquipped'] is True and gear['eligible'] is True,'piece')
        value = receipt[MOD]
        need(type(value) is int,'modifier-unknown')
        out[MOD] = value
        need(value>0,'modifier-nonpositive')
    except KeyError as exc:
        out['issue']='missing-'+str(exc.args[0])
    except ValueError as exc:
        out['issue']=str(exc)
    except (TypeError,AttributeError):
        out['issue']='invalid-field'
    return out
