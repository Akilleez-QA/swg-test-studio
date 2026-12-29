"""Offline one-use halo input only. No creation, learning, craft or result assertion."""
from hashlib import sha256
from pathlib import Path
import re
if __package__:
    from . import plan1607,road1605
else:
    import plan1607,road1605

KEY='item_efol_halo_hat_schematic'
DRAFT='object/draft_schematic/clothing/clothing_hat_loveday_halo_02.iff'
TOOL='object/tangible/crafting/station/clothing_tool.iff'
PLAYER='object/creature/player/human_male.iff'
PINS={
    'script/item/loot_schematic/loot_schematic.java':'583e14a6fc93e6e7d3ada97f52677e277f3b896f230c3118d3c111ba25ce10c0',
    'script/library/temp_schematic.java':'9a00bb8fba1a28b0cb682f3fe1deb2b7e8821dbd17bd9e2c05b4ac37c0292dde',
    DRAFT[:-3]+'tpf':'a09fc2024c768f5e16f4ca115cd0dd8da407d7d00c2d5792396c333656eca8fb',
    'object/draft_schematic/clothing/base_artisan_clothing_schematic.tpf':'f02f22c93a9a8ff481c45f78351c1af3459ec7f98bbdfaa6d52e3dc5def44bbf',
    TOOL[:-3]+'tpf':'e0b09f49326243d426c19dd7fd7b2444b635237181af89d15d03d6887b6214b9',
    'object/tangible/loot/loot_schematic/generic_limited_use.tpf':'7882102d1753e2d753c1ec9adca37d7ce228c2913a3439df9efa7282375860c7'}

def need(ok,why):
    if not ok:
        raise ValueError('halo1729-'+why)

def row(game,name,pin):
    lines=(Path(game)/'datatables/item/master_item'/name).read_bytes().splitlines()
    selected=[line for line in lines[2:] if line.startswith(KEY.encode()+b'\t')]
    need(len(selected)==1 and sha256(selected[0]).hexdigest()==pin,name)
    return dict(zip(lines[0].decode().split('\t'),selected[0].decode().split('\t')))

def resolve(shared,compiled,curve,starter,characters,game):
    source={}
    for path,pin in PINS.items():
        raw=(Path(game)/path).read_bytes()
        need(sha256(raw).hexdigest()==pin,path)
        source[path]=raw
    master=row(game,'master_item.tab','1d7c80b429f10f0457e39a85336ae3070a091cf7b7ae4b95fd08a4d9d2449380')
    stats=row(game,'item_stats.tab','cf4405ac1b9c51f6090fec8a4b2b82d940c4ef0b0fde4b4290ce137e89842ca3')
    vars_=dict(t.split('=',1) for t in stats['objvars'].split(','))
    skill=vars_['string:loot_schematic.skill_req']
    need(vars_=={'string:loot_schematic.schematic':DRAFT,'int:loot_schematic.uses':'1',
                 'string:loot_schematic.skill_req':'class_domestics_phase2_novice'}
         and master['scripts']=='item.loot_schematic.loot_schematic'
         and master['template_name'][:-3]+'tpf' in PINS,'limited-item')
    draft=source[DRAFT[:-3]+'tpf'].decode()
    shared_name=re.search(r'sharedTemplate = "([^"]+)"',draft)[1]
    shared_bytes=(Path(shared).parent/(shared_name[:-3]+'tpf')).read_bytes()
    need(sha256(shared_bytes).hexdigest()=='978ad0a23e1cc1a35932cfb34490be8b0f9373a39ea2cc4ac28af6641422094c','shared-draft')
    slots=[(name,int(count)) for name,count in re.findall(r'ingredient = "([^"]+)", count = (\d+)',draft)]
    need(len(slots)==draft.count('optional = false')==5 and 'skillCommands = ["unskilled"]' in draft,'slots')
    tree=(Path(shared)/'resource/resource_tree.tab').read_bytes()
    need(sha256(tree).hexdigest()=='b4c63638a30b08bcd99af73f206f7754488e39838b71e04b881de027dac2b213','resource-tree')
    enums=[line.split(b'\t')[1] for line in tree.splitlines()[2:] if b'\t' in line]
    need(all(enums.count(k.encode())==1 and n>0 for k,n in slots),'resource-enum')
    data=road1605._inputs(shared,compiled)
    key='trader_0a'
    track=data[1][key]
    rank=track['skills'].index(skill)+1
    required=sum(track['requirements'][k]['cost'] for k in track['skills'][:rank])
    level=next(r['level'] for r in data[2] if r['xp_required']>=required)
    request=dict(template=key,profession='trader',creation='crafting_artisan',
                 progression={key:dict(level=level,xpType='crafting',rank=rank,skills=[skill])})
    plan=plan1607.resolve(shared,compiled,curve,starter,characters,request,PLAYER)
    args,fields=road1605._resolve(data,request)
    need(args==plan['road'] and fields[4]==required and plan['training'] is None
         and plan['setup']['starter1591']==[key,'crafting_artisan',track['skills'][0]],'profession')
    return dict(plan=plan,level=level,xp=required,primary=args[1][:rank],skill=skill,
                item=dict(key=KEY,template=master['template_name'],script=master['scripts'],
                          draft=DRAFT,skill=skill,uses=1),
                shared=shared_name,tool=TOOL,complexity=int(re.search(r'^complexity = (\d+)',draft,re.M)[1]),
                slots=slots)

def inspect(profile,binding,cut,verify):
    """Studio verifies the original paired W8 binding plus the pre-use inventory cut."""
    if not callable(verify) or verify(binding,cut) is not True:
        return 'unverified'
    try:
        need(binding==cut['binding'] and binding['ordinary'] is True and binding['continuous'] is True,'binding')
        for k in ('attempt','session','build','generation','window','recipeSession'):
            need(type(binding[k]) is str and binding[k].strip(),k)
        for k in ('current','complete','fresh','exclusive','roadVerified','featuresVerified','hasSkill'):
            need(cut[k] is True,k)
        need(cut['setup']==profile['plan']['setup'] and cut['primary']==profile['primary'],'profession')
        for k in ('level','xp'):
            need(type(cut[k]) is int and cut[k]==profile[k],k)
        need(cut['xpType']=='crafting' and type(cut['bank']) is int and cut['bank']==0,'xp-bank')
        need(cut['known'] is False and cut['temporaryUses'] is None,'already-known-or-stale')
        item=cut['item']
        ids=set()
        for obj,life in [(binding['actor'],binding['actorLife']),(binding['bag'],binding['bagLife']),
                         (item['id'],item['life'])]:
            need(type(obj) is str and re.fullmatch('[1-9][0-9]{0,18}',obj)
                 and 1<int(obj)<2**63 and obj not in ids and type(life) is int and life>0,'identity')
            ids.add(obj)
        need(item['parent']==binding['bag'] and item['owner']==binding['actor'] and item['forSale'] is False
             and item['inTrade'] is False and item['static'] is True and item['scriptAttached'] is True,'custody')
        need(item['type'] is None or type(item['type']) is int and item['type']==1,'type')
        for k,v in profile['item'].items():
            need(type(item[k]) is type(v) and item[k]==v,k)
        need(item['useOffered'] is True,'item-use')
        need(cut['toolTemplate']==profile['tool'] and cut['toolAvailable'] is True
             and type(cut['complexityLimit']) is int and cut['complexityLimit']>=profile['complexity'],'tool')
        supplies=cut['resources']
        need(type(supplies) is list and len(supplies)==len(profile['slots']),'resources')
        for i,((key,count),stock) in enumerate(zip(profile['slots'],supplies),1):
            need(stock['requiredClass']==key and stock['eligible'] is True
                 and type(stock['available']) is int and stock['available']>=count,'resource-'+str(i))
    except KeyError as e:
        return 'missing-'+str(e.args[0])
    except ValueError as e:
        return str(e)
    except TypeError:
        return 'invalid-shape'
    return None
