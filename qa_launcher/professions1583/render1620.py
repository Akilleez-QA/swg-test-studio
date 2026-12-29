"""Build reversible Medic level-only deltas for an independently verified successor."""
from pathlib import Path
import difflib
import re
import sys

from hashlib import sha256
PRIOR_DIGEST = 'a053a78a524e23c8fb2414fe42b13ee8b10b49a5b994f2a9968607880078bb4b'
FILES = ('receipt1471.py', 'medic404.mjs', 'combat1476.mjs')


def render(root, generation):
    if not re.fullmatch('[0-9a-f]{64}', generation) or generation == '0'*64 or sha256(generation.encode()).hexdigest() == PRIOR_DIGEST:
        raise ValueError('verified successor generation required')
    before = {k: (Path(root)/k).read_text() for k in FILES}
    after = dict(before)

    def replace(name, old, new):
        if after[name].count(old) != 1:
            raise ValueError('incompatible source: '+name)
        after[name] = after[name].replace(old, new)

    py, host, watch = FILES
    replace(py, """ medic1563.ready(msg)
 expected=dict(profession='medic_1a',level=40,learned=17,""", """ medic1563.ready(msg)
 level=msg['level']
 if msg['generation']=='@GEN@':
  require(type(level) is int and 40<=level<=43 and
          all(msg['m404'][phase]['level']==level for phase in ('before','after')),'level')
 else:
  require(type(level) is int and level==40,'level')
 expected=dict(profession='medic_1a',learned=17,""".replace('@GEN@', generation))
    replace(watch, 'export function watch1476(plan,receipt,{Reader,opcode,combatEvent}){',
            """export function stableMedicLevel1620(r){
  if(r.generation!=='@GEN@')return r.level===40
  const a=r.m404?.before,b=r.m404?.after
  return Number.isInteger(r.level)&&r.level>=40&&r.level<=43&&
    a?.level===r.level&&b?.level===r.level&&a.xp===b.xp&&
    [a,b].every(x=>integer(x.bank)&&integer(x.xp)&&x.xp===1239300+x.bank)
}

export function watch1476(plan,receipt,{Reader,opcode,combatEvent}){""".replace('@GEN@', generation))
    replace(watch, "r.profession==='medic_1a'&&r.level===40&&r.learned===17",
            ("r.profession==='medic_1a'&&stableMedicLevel1620(r)&&\n"
             "    (p.generation!=='"+generation+"'||p.level===r.level)&&r.learned===17"))
    replace(host, 'import {watch1476,decode1476}', 'import {watch1476,decode1476,stableMedicLevel1620}')
    replace(host, 'Number.isInteger(r.level)&&r.level===40', 'stableMedicLevel1620(r)')
    for check in ('o.level===level', 'living(a,setup.level,after)', 'r.certified===true', "t.kind==='ordinary'"):
        if check not in after[host]:
            raise ValueError('missing guard: '+check)
    def delta(x, y):
        return ''.join(''.join(difflib.unified_diff(x[k].splitlines(True), y[k].splitlines(True),
            'a/'+k, 'b/'+k, n=2)) for k in FILES)
    return delta(before, after), delta(after, before)


if __name__ == '__main__':
    _, source, generation, target = sys.argv
    forward, inverse = render(source, generation)
    out = Path(target)
    out.mkdir(exist_ok=False)
    (out/'forward.patch').write_text(forward)
    (out/'inverse.patch').write_text(inverse)
