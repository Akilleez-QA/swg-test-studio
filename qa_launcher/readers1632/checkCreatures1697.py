"""Offline reference only. No game or generated assets are distributed."""
from pathlib import Path
from copy import deepcopy
import sys,json,runpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from creatures1697 import match1697,digest,PATH
parser,mapping,fixture=map(Path,sys.argv[1:])
assert digest(parser.read_bytes())=='7ea0147ba415d3857a720d0d426868ebd6b2a3d8a1c111df297ce660ddf741ce'
Table=runpy.run_path(str(parser))['Table']
assert digest(mapping.read_bytes())=='040873c9d632e6f4fd4a5b1f27fc28f3f216935d25ac1fc29b645b15d7e45206'
m=json.loads(mapping.read_bytes())
b=fixture.read_bytes()
assert digest(b)=='282a83285e4ec0f3027312930e1ff453ec4603d63bcc71d50a15b0dcd8eece8f'
job=dict(generation='a'*64,build='b'*64)
def read(raw=b,reference=m,**delta):
    w=dict(job,path=PATH,built=digest(raw or b''),loaded=digest(raw or b''),huntMethods=m['huntMethods'])
    w.update(delta)
    return match1697(reference,raw,job,w,authenticate=lambda x:x,Table=Table)
result=read()
assert result['first'] is None and len(result['tickets'])==4 and all(x['matched'] is True for x in result['tickets'].values()),result
for n,x in result['tickets'].items():
    r=x['actual']
    print(n,x['key'],r['where'],r['scene'],r['scope'],r['BaseLevel'],r['difficultyClass'])
for out in [read(None),read(b[:-2]),read(generation='c'*64),read(build=None),read(loaded='e'*64),read(huntMethods=None)]:
    assert out['first'] and all(x['matched'] is None for x in out['tickets'].values())
t=Table(b)
def one(out,n,field):
    assert out['first']['field']==field and out['tickets'][n]['matched'] is False
    assert all(x['matched'] is True for k,x in out['tickets'].items() if k!=n)
t.raw.append(t.find('jabba_thug'))
one(read(t.encode()),'908','occurrences')
t.raw.pop()
t.find('mand_bunker_blksun_assassin')[t.keys.index('where')]=b'yavin4\0'
one(read(t.encode()),'909','where')
cross=deepcopy(m)
cross['tickets']['910']['scope']='outdoor'
one(read(reference=cross),'910','scope')
cross=deepcopy(m)
del cross['tickets']['904']['scene']
assert read(reference=cross)['tickets']['904']['matched'] is None
print('PASS reference only, synthetic provenance and incomplete / crossed inputs')
cross=deepcopy(m)
cross['tickets']['909']['creatures']['mand_bunker_blksun_assassin']['rowSHA256']='f'*64
assert read(reference=cross)['tickets']['909']['matched'] is None
