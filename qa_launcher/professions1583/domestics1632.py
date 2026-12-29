"""Build input only. The publication owner supplies the authorized tester at composition."""
from hashlib import sha256
from pathlib import Path
import json
from tempfile import TemporaryDirectory
if __package__:
    from . import generate, plan1607, road1605, selector1591
else:
    import generate, plan1607, road1605, selector1591


def need(ok, why):
    if not ok:
        raise ValueError('domestics-' + why)


def compose(shared, compiled, characters, tester):
    need(type(tester) is str and tester=='W5', 'missing-sealed-tester')
    key = 'trader_0a'
    inputs = road1605._inputs(shared, compiled)
    with TemporaryDirectory() as tmp:
        curve, starter = (Path(tmp)/p for p in ('curve','starter'))
        curve.write_bytes(generate.generate(shared, compiled))
        starter.write_bytes(selector1591.inventory(shared, compiled, curve))
        steps = []
        for level, rank, skill, target, bank in (
                (69,18,'class_domestics_phase3_master',7278700,967900),
                (70,19,'class_domestics_phase4_novice',7626600,0)):
            q = dict(level=level, maxLevel=level, xpType='crafting', rank=rank, skills=[skill])
            spec = dict(template=key, profession='trader', creation='crafting_artisan', progression={key:q})
            plan = plan1607.resolve(shared,compiled,curve,starter,characters,spec,
                                    'object/creature/player/human_male.iff')
            args, fields = road1605._resolve(inputs, spec)
            path = args[1]
            need(plan['road']==args and plan['training'] is None and plan['requiredGameFeatures']==0
                 and plan['setup']['starter1591']==[key,'crafting_artisan','class_domestics_phase1_novice']
                 and len(path)==24 and path[rank-1]==skill and fields[4]==target
                 and sum(fields[6::3][:rank])+bank==target and bank<fields[6::3][rank], 'road')
            steps.append((plan,fields))
    need(steps[0][1][5:]==steps[1][1][5:] and steps[0][0]['setup']==steps[1][0]['setup'], 'drift')
    seal = sha256('|'.join(map(str,[tester,'bait607',*steps[0][1]])).encode('ascii')).hexdigest()
    road = Path(road1605.__file__).with_name('road1591.in').read_bytes()
    need(sha256(road).hexdigest()==road1605.FRAGMENT, 'road-template')
    road = road.decode().replace('boolean p1591Road(', 'boolean domesticRoad1632(').replace('@PIN@',seal)
    body = Path(__file__).with_name('domestics1632.in').read_text()
    need(body.count('@ROLE@')==body.count('@PATH@')==1, 'anchors')
    return steps[0][0]['setup'], road+body.replace('@ROLE@',tester).replace('@PATH@',','.join(map(json.dumps,path)))
