"""Bounded 404 setup evidence after authenticated envelope verification."""
def ranks(group,n):
    return ['expertise_me_'+group+'_'+str(i+1) for i in range(n)]

RANKS=(ranks('strength',4)+ranks('carbine_damage',4)+ranks('dueterium_rounds',1)+
       ranks('agility',3)+ranks('humanoid_crits',3)+['expertise_me_agility_4','expertise_me_burst_1'])
INTS='level xp bank earned allocated free modBase modTotal procBase proc'.split()
BOOLS=['burstAvailable','procActive']
FIELDS=set(INTS+BOOLS+['modKey'])
KEY='expertise_damage_weapon_2'

def need(ok):
    if not ok:raise ValueError('404 authenticated setup fields inconsistent')

def read(data,allowed):
    need(type(data) is dict and set(data)=={'before','after','trained','finding','firstMissing'})
    names=data['trained']
    need(type(names) is list and names==RANKS[:len(names)])
    out={'trained':len(names)}
    for field in ('before','after'):
        row=data[field]
        if row is not None:
            need(type(row) is dict and set(row)==FIELDS)
            need(all(row[k] is None or type(row[k]) is int and abs(row[k])<2**53 for k in INTS))
            need(all(row[k] is None or type(row[k]) is bool for k in BOOLS))
            need(row['modKey'] in (KEY,None))
        out[field]=row
    allowed=set(allowed)|{'m404-'+x for x in 'command proc-mod proc-list accuracy baseline bank extra interference xp'.split()}|{
        side+'.'+name for side in ('before','after') for name in 'level bank xp earned allocated burst accuracy modifiers proc list'.split()}
    for field in ('finding','firstMissing'):
        code=data[field]
        need(code is None or type(code) is str and 0<len(code)<=64)
        out[field]=code if code is None or code in allowed or code in FIELDS else 'unknown'
    return out

def ready(msg):
    data=msg['m404']
    read(data,())
    need(data['trained']==RANKS)
    first,last=data['before'],data['after']
    level=msg['level']
    need(type(level) is int and 40<=level<=43)
    earned=20 if level<42 else 21
    for row,n in ((first,0),(last,17)):
        need(row is not None and row['level']==level and row['earned']==earned and
             row['allocated']==n and row['free']==earned-n and row['bank'] is not None and
             row['bank']>=0 and row['xp']==1239300+row['bank'])
    need(first['xp']==last['xp'] and first['burstAvailable'] is False)
    need(msg['burst']==('me_burst_1' if last['burstAvailable'] is True else None))
    for k in ('modKey','modBase','modTotal','proc','procActive'):
        need(type(msg[k]) is type(last[k]) and msg[k]==last[k])
