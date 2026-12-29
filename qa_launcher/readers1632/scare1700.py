"""Passive SWG-894 inputs only. No commands, grants, resets, draws or payout model."""
from hashlib import sha256
from pathlib import Path
PINS={
 'event/halloween/trick_device.java':'6633d3c43749be6b6c2ce0ae6b4328d32b2ba571b43e752a50ca702b7b33c4de',
 'library/event_perk.java':'b55cee109ac1a51550d2fc27cef1af44f406032bdf67b591492d533a30f6ad08',
 'event/halloween/trick_or_treater.java':'f9d3b1da660427cde62b73029e4b2b2a25814ec83b59109e34bfb27f77023d00',
 'library/holiday.java':'63553a90c50765b269ebf325ad8bcfa43cf548642061d39e8c28df1b9b26d2b3'}
COSTUMES=tuple('event_halloween_costume_'+x for x in ('jawa','droid','kowakian','hutt_female','toydarian'))
HAND='item_ponda_halloween_hand'
DEVICES={f'item_event_halloween_trick_device_0{i}_01':(f'object/tangible/veteran_reward/item_trick_treat_{i}.iff',i) for i in (1,2,3)}


def source(game, fragment_path):
    """Supply the matching game root and locally approved passive fragment."""
    game=Path(game)
    for name,digest in PINS.items():
        if sha256((game/'script'/name).read_bytes()).hexdigest()!=digest:raise ValueError(name)
    def rows(name):
        lines=(game/'datatables/item/master_item'/name).read_bytes().splitlines()
        return [dict(zip(lines[0].decode().split('\t'),line.decode('latin1').split('\t'))) for line in lines[2:]]
    master,stats=rows('master_item.tab'),rows('item_stats.tab')
    for k in [*DEVICES,HAND]:
        m,=[r for r in master if r.get('name')==k]
        v,=[r for r in stats if r.get('name')==k]
        if k==HAND:
            if v['buff_name']!='scary_halloween_hand' or 'item.buff_click_item' not in m['scripts'].split(','):raise ValueError(k)
        else:
            file,i=DEVICES[k]
            if (file!=m['template_name'] or 'event.halloween.trick_device' not in m['scripts'].split(',')
                or 'int:item.projector='+str(i) not in v['objvars'].split(',')):raise ValueError(k)
    fragment = Path(fragment_path).read_bytes()
    if sha256(fragment).hexdigest() != 'c83e41020549ea47aae6d9bfbd0145872f9e0b3f5225765acc15f4c909122946':
        raise ValueError('scare fragment drift')
    return fragment.decode('utf-8')


def integer(n):
    return type(n) is int and -(2**31)<=n<2**31


def cap(m):
    # Mirror timeStampCheck without executing its removals, writes or messages.
    now,n,stamp,restart,raw,flag=[m[k] for k in ('clock','counter','stamp','restart','limitInput','limitBuff')]
    if not (integer(now) and integer(raw) and type(flag) is bool and
            all(x is None or integer(x) and x>=0 for x in (stamp,restart,n))):
        raise ValueError('cap-data')
    limit=raw if raw>0 else 599
    then=stamp if stamp is not None else restart
    new=then is None or now>then
    reset=new and (flag or n is not None and restart is not None and now>restart)
    return dict(counter=n,limit=limit,newDay=new,resetBranch=reset,
                allowed=reset or n is None or n<=limit)


def inspect1700(job,row,verified):
    """One ordinary encounter. Studio authenticates each existing original boundary."""
    if not callable(verified) or verified(job,row) is not True:return {'issue':'unverified'}
    result={'issue':None}
    def need(ok,field):
        if not ok:raise ValueError(field)
    try:
        need(type(row)==dict and type(job)==dict and row.get('binding')==job,'binding')
        for k in ('attempt','session','build','generation','request_sha'):
            need(type(job.get(k))==str and job[k].strip(),k)
        for k in ('ordinary','disposable','exclusive','current','complete','compatible'):
            need(row.get(k) is True,k)
        m=row['facts']
        need(type(m)==dict,'facts')
        seen=set()
        for k in ('actor','device','target','bag'):
            x=job[k]
            need(type(x)==str and x.isascii() and x.isdigit() and len(x)<=19 and not x.startswith('0') and
                 1<int(x)<2**63 and x not in seen and m[k]==x,k)
            seen.add(x)
            need(type(job[k+'Life'])==int and job[k+'Life']>0,k+'Life')
        phase=row['phase']
        need(phase in ('speech','projector'),'phase')
        need(m['active'] is True,'endgame')
        need(m['year'] is None,'moon-year')
        need(m['running'] is False,'moon-running')
        need(m['hand'] is True,'spooky-hand')
        need(type(m['costumes'])==list and 0<len(m['costumes'])<=5 and all(x in COSTUMES for x in m['costumes']),'costume')
        need(m['treater'] is True,'treater')
        need(m['key'] in DEVICES and integer(m['quality']) and DEVICES[m['key']]==(m['template'],m['quality'])
             and m['script'] is True,'projector')
        need(integer(m['room']) and (m['room']>0 or (type(m['coin'])==str and m['coin'].isascii() and m['coin'].isdigit() and not m['coin'].startswith('0') and
             len(m['coin'])<=19 and 1<int(m['coin'])<2**63 and m['coin'] not in seen)),'coin-capacity')
        need(m['scene']==m['targetScene'] and m['scene'] in ('tatooine','naboo'),'scene')
        result['cap']=cap(m)
        need(result['cap']['allowed'],'daily-limit')
        need(type(m['actorCombat']) is bool and type(m['targetCombat']) is bool and
             (not m['actorCombat'] or not m['targetCombat']),'combat')
        if phase=='speech':
            need(type(m['city'])==str and m['city'].endswith('mos_eisley' if m['scene']=='tatooine' else 'moenia'),'city')
            need(type(m['speechRange']) in (int,float) and 0<=m['speechRange']<=11,'speech-range')
            need(integer(m['stealth']) and m['stealth']==0,'stealth')
            for k in ('vehicle','dead','beast','deadScript','celebrity','static','hologram','pending','ready'):
                need(m[k] is False,k)
            need((m['name'] is None or type(m['name']) is str) and m['name']!='halloween_vendor','vendor')
            need(integer(m['niche']) and m['niche'] in (5,10) or m['npc'] is True or m['android'] is True,'niche')
            need(type(m['mobile']) is str and 'object/mobile/' in m['mobile'],'mobile')
            need(integer(m['gameTime']) and (m['lock'] is None or integer(m['lock']) and m['gameTime']>m['lock']),'target-lock')
        else:
            need(row.get('originalTrick') is True,'ordinary-trick')
            need(m['pending'] is True and m['ready'] is True,'target-ready')
            need(type(m['deviceRange']) in (int,float) and 0<=m['deviceRange']<=30,'projector-range')
        result['phase']=phase
    except KeyError as error:result['issue']='missing-'+str(error.args[0])
    except ValueError as error:result['issue']=str(error)
    except (TypeError,OverflowError):result['issue']='invalid-field-type'
    return result
