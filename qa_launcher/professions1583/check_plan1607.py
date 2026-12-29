"""Offline ordinary Medic source join. No game action, grants, signing or measured results."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parent))
import generate, selector1591, plan1607


def check(shared, compiled, characters):
    key='medic_1a'
    def line(name,count):
        return ['expertise_me_'+name+'_'+str(i+1) for i in range(count)]
    agility=line('agility',4)
    ranks=(line('strength',4)+line('carbine_damage',4)+line('dueterium_rounds',1)
           +agility[:3]+line('humanoid_crits',3)+agility[3:]+line('burst',1))
    spec=dict(template=key, profession='medic', creation='science_medic',
              progression={key:dict(level=40,maxLevel=43,xpType='combat_general')},
              expertise=dict(trained=ranks,abilities=['me_burst_1']))
    with TemporaryDirectory() as tmp:
        curve=Path(tmp)/'progression.json'
        starters=Path(tmp)/'ordinary1591.json'
        curve.write_bytes(generate.generate(shared,compiled))
        starters.write_bytes(selector1591.inventory(shared,compiled,curve))
        def join(**changes):
            return plan1607.resolve(shared,compiled,curve,starters,characters,
                                   dict(spec,**changes),'object/creature/player/human_male.iff')
        out=join()
        if (out['setup']['starter1591']!=[key,'science_medic','class_medic_phase1_novice']
            or out['road'][2:]!=('combat_general',40,43) or len(out['road'][1])!=24
            or out['training'].count('expertise_me_')!=17
            or not out['training'].endswith('new int[]{16,17,30}')
            or out['requested']!=spec or out['requiredGameFeatures']!=0):
            raise RuntimeError('joined-input-drift')
        def reject(stage,**kw):
            try:join(**kw)
            except ValueError as exc:
                if str(exc).startswith('plan1607-'+stage):return
                raise
            raise RuntimeError('accepted-'+stage)
        reject('request',tracks=['politician'])
        reject('request',equipment={'unsupported':True})
        reject('registry',creation='jedi')
        reject('road',progression={key:{'level':40,'bank':0}})
        reject('training',expertise={'trained':ranks[1:]})
        starters.write_bytes(b'bad')
        reject('sources-digest-starter')
        print('Medic source flow and six refusal checks passed')

if __name__=='__main__':
    check(*sys.argv[1:])
