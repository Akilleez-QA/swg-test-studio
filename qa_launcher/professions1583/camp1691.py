"""One original Tatooine camp. No spawn, candidate search, action, roll or award."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
if __package__:
    from . import generate,selector1591,plan1607
else:
    import generate,selector1591,plan1607

PINS={
    'mob/creatures.tab':'218f8ee1bda71e455969ecb79e16b1683ce02e0fc74c2775da71f7b37514441e',
    'npc_lair/jabba_camp.tab':'5ee9ff5a263294f6d37617079d6cedb075a0141af6a0e3d46b7e6213f147163a',
    'spawning/spawn_lists/tatooine/southwestern_desert.tab':'8acfc80106fb1949bf33d9b69dd24b9e6ee7f9fca28d347ecc30087855b2b573'}
SLOTS=tuple('eow_scavenger_'+s for s in ('blackscale','huurton','meatlump','holoshroud','hutt_transponder','blacksun_scanner'))
KEY='jabba_thug'
CAMP='jabba_camp'
TEMPLATE='object/tangible/lair/npc_lair.iff'


def pinned(path,digest):
    data=Path(path).read_bytes()
    if sha256(data).hexdigest()!=digest:raise ValueError('reference-'+Path(path).name)
    return data


def reference(tables,loot):
    pinned(loot,'110c32d3f165fc3b78ebc135a2ef033c645b8e534d197433feff082b767cfdf1')
    def rows(name):
        lines=pinned(Path(tables)/name,PINS[name]).decode('latin1').splitlines()
        return [dict(zip(lines[0].split('\t'),line.split('\t'))) for line in lines[2:]]
    mobs,camp,spawns=map(rows,PINS)
    mob,=[r for r in mobs if r.get('creatureName')==KEY]
    poi,=[r for r in spawns if r.get('strLairType')==CAMP]
    if (mob['where']!='tatooine' or mob['BaseLevel']!='13' or mob['template']!='tatooine_jabba_thief'
        or not any(r.get('mobiles')==KEY for r in camp) or poi['strTemplate']!=TEMPLATE
        or (poi['intMinDifficulty'],poi['intMaxDifficulty'])!=('15','20')):
        raise ValueError('camp-data')
    return mob,poi


def compose(shared,compiled,characters,tables,loot,host,*,fragment):
    if sha256(fragment).hexdigest()!="56e2110e8b9c46f10d5299e4420ee77329a33f796710c511f23627296b56b34d":raise ValueError("camp-fragment")
    reference(tables,loot)
    text=Path(host).read_text()
    base=text[text.index('    private static String h1049Ordinary('):text.index('    private static String h1049Slots(')]
    if sha256(base.encode()).hexdigest()!='a20dd831af031d13363b12ba647a7edbfbf88487ccb01a0f2813b0b62d7694a6':
        raise ValueError('ordinary-source')
    base=base.replace('h1049Ordinary','ordinary1691').replace('"corellia"','"tatooine"')
    spec=dict(template='commando_1a',profession='commando',creation='combat_marksman',
              progression={'commando_1a':dict(level=20,maxLevel=20,xpType='combat_general')})
    with TemporaryDirectory() as tmp:
        curve,starter=Path(tmp)/'curve',Path(tmp)/'starter'
        curve.write_bytes(generate.generate(shared,compiled))
        starter.write_bytes(selector1591.inventory(shared,compiled,curve))
        plan=plan1607.resolve(shared,compiled,curve,starter,characters,spec,'object/creature/player/human_male.iff')
    if plan['training'] is not None or plan['requiredGameFeatures']!=0:raise ValueError('ordinary-plan')
    return plan,base+fragment.decode('utf-8')


def resolve(job,row,verified):
    """Studio authenticates fresh custody, complete inventory and unchanged local lives."""
    if not callable(verified) or verified(job,row) is not True:return {'issue':'unverified'}
    def fail(k,want,got):return dict(issue=k,expected=want,actual=got)
    if type(job)!=dict or type(row)!=dict:return fail('record','bound maps',None)
    for k in ('attempt','build','generation','session','request_sha'):
        if type(job.get(k))!=str or not job[k]:return fail(k,'bound',None)
    if row.get('binding')!=job:return fail('binding','original',None)
    ids=set()
    for k in ('actor','bag','camp','target'):
        x=job.get(k)
        if not (type(x)==str and x.isascii() and x.isdigit() and len(x)<=19 and x[0]!='0'
                and 1<int(x)<2**63 and x not in ids):return fail(k,'unique ID',x)
        ids.add(x)
        life=job.get(k+'Life')
        if type(life)!=int or life<1:return fail(k+'Life','positive',life)
    for k in ('fresh','ordinary','exclusive','current','compatible','inventoryComplete','noPriorTransponder','combatReady'):
        if row.get(k) is not True:return fail(k,True,row.get(k))
    facts=row.get('facts')
    if type(facts)!=dict:return fail('facts','original observation',None)
    expected={k:job[k] for k in ('actor','bag','camp','target')}
    expected.update(skillTemplate='commando_1a',actorLevel=20,starter=True,scene='tatooine',targetScene='tatooine',
        campScene='tatooine',key=KEY,storyteller=False,mission=False,poi=True,lair=CAMP,template=TEMPLATE,
        script=True,mobile=KEY,npcAvailable=True,attackable=True,slotName=SLOTS[4],active=True,configured=True)
    for k,w in expected.items():
        v=facts.get(k)
        if type(v)!=type(w) or v!=w:return fail(k,w,v)
    slots=facts.get('slots')
    if type(slots)!=dict or set(slots)!=set(SLOTS):return fail('slots',SLOTS,slots)
    # Preserve all six original observations in W5's 22703..22708 order.
    # Only the transponder needs an empty slot. A missing reading is never zero.
    for k in SLOTS:
        if type(slots[k])!=int or not 0<=slots[k]<=2**53-1:
            return fail(k,'measured nonnegative safe integer',slots[k])
    if slots[SLOTS[4]]!=0:return fail(SLOTS[4],0,slots[SLOTS[4]])
    for k,lo,hi in [('room',1,None),('targetLevel',1,90),('difficulty',15,20),('size',1,None),('index',0,facts.get('size')-1 if type(facts.get('size'))==int else None)]:
        v=facts.get(k)
        if type(v)!=int or v<lo or hi is not None and v>hi:return fail(k,[lo,hi],v)
    c=facts.get('chance')
    if type(c) not in (int,float) or not 0<c<=100:return fail('chance','(0,100]',c)
    return dict(issue=None,eligible=True,targetLevel=facts['targetLevel'],chance=c,slots=[slots[k] for k in SLOTS])
