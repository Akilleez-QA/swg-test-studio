"""Offline source composition only. No checkout edits or observer registration."""
from pathlib import Path
import difflib, hashlib, importlib.util

LIB='sku.0/sys.server/compiled/game/script/library/'
GCW,UTILS,LOOT=[LIB+n+'.java' for n in ('gcw','utils','loot')]
HANDLERS='sku.0/sys.server/compiled/game/script/event/endgame/'
BASE={GCW:'df5709d7371466db7c2bf97a2f0cd763f16eff123156df88a2a930be6b72a765',
      UTILS:'6a4b901f2e2824fde29003a086cc2d37f0865fd6f953412eb696f71c1783866e',
      LOOT:'ea039263ba8d6396fb9b1e8720f6aa67b3c58c2f02b47fc947f5bb128de71048'}
def sha(b):return hashlib.sha256(b).hexdigest()
def check(condition,why):
    if not condition:raise ValueError(why)
def pin(b,digest):
    check(sha(b)==digest,'drift '+digest[:8])
    return b
def module(p,h):
    pin(p.read_bytes(),h)
    spec=importlib.util.spec_from_file_location(p.stem,p)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def hooks(base, donor, w9, w7):
    for k,h in BASE.items():pin(base[k],h)
    w9,w7=Path(w9),Path(w7)
    pin((w9/'trace1682.inc').read_bytes(),'9b75776d6421f9c29c96b8c235655bb2489ee04efc604c6a6664786374fdae4b')
    pin((w7/'capture1682.inc').read_bytes(),'eaa090968f51ce29af05088df8ea0cfb1a3659b26e86dba108805b859bf8cca5')
    a=module(w9/'strike1682.py','544cc0016dfbfb9e005bb8648ddd033f9b62d3bb25b14b4f3eb812554044a5de')
    b=module(w7/'stage1682.py','a68d213e3f62898365491e1867550be96cb9fd32726ba5ca846396aebd06d078')
    g,l=a.project1682(donor,base[LOOT])
    pin(g,'e4b4909e39448e7a696cbec91327c4b130251044cb80bd9f5c927b982ad69f9a')
    # The stock base-busting scoring block differs. Only W9 hunks outside it are eligible.
    start=b'    public static final int BASE_DESTRUCTION_FULL_SHARES'
    last=b'        for (Object o : filteredList) {'
    pos=donor.index(start)
    end=donor.index(last,pos)
    left,right=donor[:pos],donor[end:]
    check(base[GCW].startswith(left) and base[GCW].endswith(right),'GCW outside scoring')
    old=donor[pos:end]
    retained=base[GCW][pos:-len(right)]
    check(g.count(old)==1 and donor.replace(old,retained,1)==base[GCW],'GCW scoring')
    g=g.replace(old,retained,1)
    u,l=b.stage1682(base[UTILS],l)
    pin(l,'3cceee61e0ac7b07ec9a0d0ab46247f5a1c9a83b325951d79faa0663b7f2ac3c')
    pin(u,'59bf9910e80956abcebbb767eb8faecf8f77ffc3aadf78072f10929942346da0')
    return {GCW:g,UTILS:u,LOOT:l}

def patch(before,after):
    return b''.join(line for k in sorted(BASE) for line in difflib.diff_bytes(
        difflib.unified_diff,before[k].splitlines(True),after[k].splitlines(True),
        ('a/'+k).encode(),('b/'+k).encode()))
def compose(before, donor, issuance_dir, custody_dir):
    """Supply the verified cumulative mapping, original GCW bytes and approved hook folders."""
    after=before|hooks(before, donor, issuance_dir, custody_dir)
    return after,patch(before,after),patch(after,before)
