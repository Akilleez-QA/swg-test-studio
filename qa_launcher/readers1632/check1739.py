"""Offline only. Check atomic metadata and paired source reuse. No installation API."""
import hashlib
import json
from pathlib import Path
import sys

def require(ok, why):
    if not ok:
        raise ValueError(why)

def pinned(raw, digest):
    require(hashlib.sha256(raw).hexdigest()==digest, "input drift")
    return raw

def check(handoff, prior, target, old, new):
    h=json.loads(pinned(handoff,'461922cd348242fee5e1d88cc590cbfc4422e2b979d4f2e0a46bd548e337f3ee'))
    p=json.loads(pinned(prior,'869cbba3ef107fa3720b2ddb237aa08ac7411bfd7e34f978c9d13f115e6c9a45'))
    t=json.loads(pinned(target,h['bindings']))
    inv=h['inverse']
    require(inv['generation']==h['generation_excluded']==t['previous_generation_excluded'],'generation')
    before,after=p['expected_static'],t['expected_static']
    require(len(before)==23 and before.keys()==after.keys() and
            {k for k in before if before[k]!=after[k]}=={'combat_base','player_utility','auto766'},'binding drift')
    missing='data/sku.0/sys.server/compiled/game/script/library/dot$Fire1567.class'
    require(inv['absent']==[missing] and len(inv['restore'])==4 and
            set(h['forward'])==set(inv['restore'])|{missing},'class scope')
    for bindings,classes,source in ((before,inv['restore'],old),(after,h['forward'],new)):
        pinned(source,bindings['auto766'])
        for k in ('player_utility','combat_base'):
            require([v for path,v in classes.items() if path.endswith('/'+k+'.class')]==[bindings[k]],k)
        start=b'    private static String labels1468('
        end=b'    }\n'
        block=source[source.index(start):].split(b'\n'+end,2)
        require(len(block)==3 and b'private static void pair1468(' in block[1],'pair boundary')
        pinned((b'\n'+end).join(block[:2]),'f983264c7026ffd09e77cf48063900a4e453b4f381ebeeafe451723c8d2cd151')
    return True

if __name__=='__main__':
    require(len(sys.argv)==6,"supply handoff, inverse bindings, forward bindings, original and candidate helper files")
    args=[Path(name).read_bytes() for name in sys.argv[1:]]
    check(*args)
    for n in range(len(args)):
        bad=args.copy()
        bad[n]+=b' '
        try:check(*bad)
        except ValueError:continue
        raise AssertionError(n)
    print('23 fields, 3 changed, paired source identical, 4 restores + 1 absence, 5 drift refusals')
