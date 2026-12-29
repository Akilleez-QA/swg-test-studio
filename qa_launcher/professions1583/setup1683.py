"""Offline release input. Resolve one fresh Trader and one combined plan only."""
from hashlib import sha256,sha1
from pathlib import Path
from tempfile import TemporaryDirectory
if __package__:
    from . import generate,selector1591,plan1607
else:
    import generate,selector1591,plan1607

FAMILIES={'imperial':'final_data_disk','rebel':'final_data_disk_rebel'}
TRADERS=('trader_0a','trader_0b','trader_0c','trader_0d')


FILES = {
    'datatables/item/master_item/item_stats.tab': 'fde056cedb8d028206ac3ea573bbbb4f22c1bd4d',
    'datatables/item/master_item/master_item.tab': 'c0e39b1688195d66f0fefece15906e01b5526032',
    'object/tangible/content/eow/final_data_disk.tpf': '1b18255e99a38c43769a022782289b17dbdb3dac',
    'object/tangible/content/eow/final_data_disk_rebel.tpf': '160bc01229268b0a7e0de16e115fa8995e42098c',
    'object/tangible/space/story_loot/loot_imperial_battle_plans.tpf': '99c4110bae32fe7ebf4a907b74e78357570149b1',
    'object/tangible/space/story_loot/loot_rebel_battle_plans.tpf': 'b5d740ee2ecb351ba4a6f33bdbee2089edb37a88',
    'script/event/endgame/encrypted_battleplan.java': 'ba867d883f3785595a427b8f8da56f3b0cbfbb27',
}


def published(root):
    game = Path(root) / 'dsrc/sku.0/sys.server/compiled/game'
    for path, expected in FILES.items():
        src = (game / path).read_bytes()
        if sha1(b'blob '+str(len(src)).encode()+b'\0'+src).hexdigest() != expected:
            raise ValueError('786-source-'+Path(path).name)


def compose(shared,compiled,characters,p17,*,fragment,template,faction):
    if template not in TRADERS or faction not in FAMILIES:raise ValueError('786-selection')
    """Supply the cb5655e30 checkout under p17/dsrc and the approved private QA fragment."""
    published(p17)
    if sha256(fragment).hexdigest() != 'e5061c10b30f3acf5f0070a4b9785cced8fcfb6a4311abde219f974add815bbb':
        raise ValueError('786-fragment')
    spec=dict(template=template,profession='trader',creation='crafting_artisan')
    with TemporaryDirectory() as d:
        curve,starters=Path(d)/'curve',Path(d)/'starters'
        curve.write_bytes(generate.generate(shared,compiled))
        starters.write_bytes(selector1591.inventory(shared,compiled,curve))
        p=plan1607.resolve(shared,compiled,curve,starters,characters,spec,'object/creature/player/human_male.iff')
    if p['road'] is not None or p['training'] is not None or p['requiredGameFeatures']!=0:
        raise ValueError('786-starter')
    body=fragment.decode('utf-8')
    for k,value in dict(TEMPLATE=template,FAMILY=faction,STARTER=p['setup']['starter1591'][2],
                        FILE=FAMILIES[faction]).items():
        tag='@'+k+'@'
        if body.count(tag)!=1:raise ValueError('786-anchor-'+k)
        body=body.replace(tag,value)
    return p['setup'],body
