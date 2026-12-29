"""In-memory incremental overlays after U1691 and U1616. No enrollment or calls."""
import difflib,hashlib,importlib.util,re
from pathlib import Path
AUTO='auto766.java.inc'
PLAYER='sku.0/sys.server/compiled/game/script/player/player_utility.java'
LOOT='sku.0/sys.server/compiled/game/script/library/loot.java'
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,why):
    if not ok:raise ValueError(why)
def read(p,h):
    b=p.read_bytes()
    require(sha(b)==h,'drift '+p.name)
    return b
def presence(auto,patch):
    chunks=re.split(rb'(?m)^@@ [^\n]+\n',patch)[1:]
    require(len(chunks)==2,'presence scope')
    for chunk in chunks:
        a,b=[b''.join(x[1:] for x in chunk.splitlines(True) if x[:1] in (b' ',sign)) for sign in (b'-',b'+')]
        require(auto.count(a)==1,'settings anchor')
        auto=auto.replace(a,b,1)
    return auto
def delta(a,b):
    return b''.join(line for k in (AUTO,PLAYER,LOOT) for line in difflib.diff_bytes(
        difflib.unified_diff,a[k].splitlines(True),b[k].splitlines(True),
        ('a/'+k).encode(),('b/'+k).encode()))
def compose(original,capture_fragment,presence_patch):
    for k,h in [(AUTO,'fd84ecf688ba26fb7e7b2aa4d3a58f8b012a03679ce955057ca861a353645cf3'),
                (PLAYER,'be79ee1fdca15d3dd8a81eb542e4bad42b50c4d89d739cd931fdf70a4ca5368d'),
                (LOOT,'3cceee61e0ac7b07ec9a0d0ab46247f5a1c9a83b325951d79faa0663b7f2ac3c')]:
        require(sha(original[k])==h,'preimage '+k)
    if __package__:
        from . import capture1691 as hook
    else:
        import capture1691 as hook
    loot=hook.capture1691(original[LOOT],capture_fragment)
    patch=presence_patch
    require(sha(patch)=='d7481e25689c5aa5d2558e4e23551ab07f87c32b853995b676333b68bcd5b532','presence drift')
    auto=presence(original[AUTO],patch)
    old,new=[x.replace(b'\n',b'\r\n') for x in (original[AUTO],auto)]
    require(original[PLAYER].count(old)==1,'host include')
    player=original[PLAYER].replace(old,new,1)
    require(player==presence(original[PLAYER],patch.replace(b'\n',b'\r\n')),'host alignment')
    after=original|{LOOT:loot,AUTO:auto,PLAYER:player}
    return after,delta(original,after),delta(after,original)
