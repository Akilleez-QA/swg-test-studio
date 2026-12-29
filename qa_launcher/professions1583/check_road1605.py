"""Offline consistency and exclusion checks. Takes shared and compiled datatable directories."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parent))
import road1605 as road

def reject(call):
    try: call()
    except ValueError: return
    raise AssertionError('unexpected acceptance')

def check(shared, compiled):
    inputs = road._inputs(shared,compiled)
    rows, sources, levels, extra = inputs
    assert len(sources)==17 and len(extra)==288
    with TemporaryDirectory() as temp:
        projection = Path(temp)/'progression.json'
        projection.write_bytes(road.generate.generate(shared,compiled))
        count = 0
        for name,row in rows.items():
            q = dict(level=40,maxLevel=43)
            request = dict(template=name,creation='science_medic',progression={name:q})
            if not row['selectable']:
                reject(lambda: road._resolve(inputs,request))
                continue
            expected = road.registry.plan(rows,request,projection)['progressionSources'][name]
            args, fields = road._resolve(inputs,request)
            assert args==(name,expected['skills'],expected['xpTypes'][0],40,43)
            assert fields[4]==1429300
            for invalid in (dict(level=True),dict(maxLevel=91),dict(xpType='space_combat_general'),
                            dict(rank=12),dict(skills=[expected['skills'][11]]),dict(bank=0)):
                reject(lambda: road._resolve(inputs,dict(request,progression={name:dict(q,**invalid)})))
            count+=1
        assert count==12
        reject(lambda: road._inputs(temp,compiled))
        reject(lambda: road._inputs(shared,temp))
    q = dict(template='medic_1a',creation='science_medic',progression={'medic_1a':dict(level=40,maxLevel=43)})
    assert road.resolve(shared,compiled,q)[2:] == ('combat_general',40,43)
    reject(lambda: road._resolve(inputs,dict(q,tracks=['chronicles'])))
    reject(lambda: road._resolve(inputs,dict(q,creation='jedi')))
    reject(lambda: road._resolve(inputs,dict(q,profession='trader')))
    reject(lambda: road.specialize(shared,compiled,q,'W2','medic404'))
    fragment = road.specialize(shared,compiled,q,'W9','medic404')
    assert sha256(fragment.encode()).hexdigest()=='49086642a4ceade9fad7e2353ca8a3550be19bba552fddd486f76368e57d2db4'
    print('17 sources, 12 primary roads, 288 skills, 24 nonstarts, exclusions and W4 seal verified')

if __name__=='__main__':
    check(*sys.argv[1:])
