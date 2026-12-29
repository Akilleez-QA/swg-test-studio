"""Offline projections only. Inputs come from authenticated reads, never an admission grant."""
from math import isfinite, hypot
import re

CLIENT = '7be64adbab16525ce8d178e17ac21c3fb17246c1'
SERVER = 'd790dd21914d96d5266f3769c1bf1c65e4522aea'
PARTICLE = 'appearance/pt_snow_lifeday.prt'
NATIVE = 'build/bin/SwgGameServer'
SCRIPT = 'data/sku.0/sys.server/compiled/game/script/'
CHANGE = {NATIVE:'build', SCRIPT+'player/player_utility.class':'player_utility',
          SCRIPT+'systems/combat/combat_base.class':'combat_base'}
SCENES = ['corellia','endor','naboo','rori','talus','tatooine']

def need(value):
    if not value:
        raise ValueError('retain original state')

def digest(value):
    return type(value) is str and re.fullmatch('[a-f0-9]{64}',value) and int(value,16)

def transition(before, after, changes, old, new, before_index, after_index):
    need(set(changes)==set(CHANGE) and len(before)==len(after)==23 and before.keys()==after.keys())
    need({k for k in before if before[k]!=after[k]}==set(CHANGE.values())|{'auto766'})
    need(old['scenes']==SCENES and old['build']==before['build'] and old['setup']==before['setup'])
    need(new==dict(old,build=after['build']) and before_index.keys()==after_index.keys())
    need({k for k in after_index if before_index[k]!=after_index[k]}==set(CHANGE))
    need(before_index['build/bin/ChatServer']==after_index['build/bin/ChatServer'])
    for path,field in CHANGE.items():
        pair=changes[path]
        need(pair['prior_absent'] is False and pair['forward']==after_index[path]==after[field]
             and pair['inverse']==before_index[path]==before[field]
             and digest(pair['inverse']) and digest(pair['forward']))
    return True

def active(row):
    events=row['events']
    need(type(events) is list and all(type(e) is str and e and ',' not in e for e in events))
    flag,year=row['enabled'],row['year']
    need(flag in ('1','true') and (year is None or type(year) is str and
         year.strip(' \t\r\n\f\v').lower() in ('2008','2009','2010','2011','all')))
    need(len(events)==len(set(events)) and row['effective_year']==('2011' if year is None else year.strip().lower()))
    need(row['active'] is ('lifeday' in events))
    return 'lifeday' in events

def point(p):
    need(type(p) is list and len(p)==3 and all(type(x) in (int,float) and isfinite(x) for x in p))
    need(hypot(p[0]+5164,p[2]+6566)<200)

def assess(pair, samples):
    """One observed cycle. Unmeasured or ambiguous views stay partial."""
    need(pair['client_source']==CLIENT and pair['server_source']==SERVER)
    for k in ('client','server','generation','birth','session'):
        need(digest(pair[k]))
    need(pair['client']==pair['running_client'] and pair['server']==pair['running_server']
         and pair['isolated'] is pair['ordinary'] is pair['fresh'] is True)
    need(len(samples)==3)
    last=-1
    clips=set()
    results=[]
    for i,row in enumerate(samples):
        need(all(row[k]==pair[k] for k in ('session','generation','birth','client','server')))
        need(row['phase']==('off','active','stopped')[i] and active(row)==(i==1)
             and row['year']==samples[0]['year'] and row['enabled']==samples[0]['enabled'])
        need(set(row['events'])-{'lifeday'}==set(samples[0]['events'])-{'lifeday'}
             and row['endgame']==samples[0]['endgame'] and type(row['endgame']) is bool)
        need(row['scene']=='tatooine' and row['camera_outside'] is row['actor_outside'] is True)
        for k in ('actor_xyz','camera_xyz'):
            point(row[k])
            need(row[k]==samples[0][k])
        times=[row[k] for k in ('state_ms','last_load_or_move_ms','clip_start_ms','clip_end_ms')]
        need(all(type(t) is int and t>=0 for t in times))
        need(last<times[0] and max(times[:2])+5000<times[2]<times[3])
        last=times[3]
        need(digest(row['clip']) and row['clip'] not in clips)
        clips.add(row['clip'])
        # A quiet frame cannot establish absence. Require the selected camera effect
        # and independent terrain/light observations with the settled clip.
        flakes=row['life_day_flakes']
        if row['appearance']!=PARTICLE or any(type(row[k]) is not bool for k in
                ('life_day_flakes','ground_preserved','light_preserved')) or row['settled_view'] is not True:
            results.append('unknown')
        elif not row['ground_preserved'] or not row['light_preserved'] or (i!=1 and flakes):
            results.append('contradiction')
        elif i==1 and not flakes:
            results.append('unknown')
        else:
            results.append('observed')
    return tuple(results)
