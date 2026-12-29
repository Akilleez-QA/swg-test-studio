"""Read-only SWG-919 intake. No installation, compilation or scene access."""
from pathlib import Path
import hashlib,json,difflib
GAME='sku.0/sys.server/compiled/game/'
SCRIPTS={'script/city/guard_spawner':'80490513f370c8ad42461935523ce8c48e4a5c27581b7662ae08eb0a9b4a134b',
         'script/city/guard_wander':'cbaf90020f0ebc89e1ab21b475d7bf86683a88a6f7f322ea53b3123ec83b87df'}
TILE='datatables/buildout/talus/talus_3_6'
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def oid(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def changes(a,b):
    return b''.join(line for k in sorted(a) for line in difflib.diff_bytes(
        difflib.unified_diff,a[k].splitlines(True),b[k].splitlines(True),
        ('a/'+k).encode(),('b/'+k).encode()))
def prepare(publication,classes,sources,index_file):
    """Supply verified publication, prior class/source roots and the effective build index."""
    p=Path(publication)
    receipt=(p/'receipt.json').read_bytes()
    need(sha(receipt)=='09b7902e0505b7ef3a243a22e9ca561360c9218b7dd38f833ac960939fd4b1f3','publication')
    spec=json.loads(receipt)
    index=Path(index_file).read_text().splitlines()
    a,b,inverse={},{},{}
    for stem,h in SCRIPTS.items():
        src=GAME+stem+'.java'
        dest='data/'+GAME+stem+'.class'
        raw=(Path(classes)/dest).read_bytes()
        need(sha(raw)==h and [x for x in index if x.endswith('  '+dest)]==[h+'  '+dest],'class inverse')
        inverse[dest]=raw
        a[src]=(Path(sources)/src).read_bytes()
        b[src]=(p/'candidate'/src).read_bytes()
        need(oid(a[src])==spec['inputs'][src] and oid(b[src])==spec['outputs'][src],'source drift')
        need(b'guardPatrolPoints' not in raw and b'guardPatrolPoints' in b[src],'already changed')
    key=GAME+TILE+'.tab'
    before,after=[(p/k/key).read_bytes() for k in ('baseline','candidate')]
    need(oid(before)==spec['inputs'][key] and oid(after)==spec['outputs'][key],'tile source')
    need(after.startswith(before) and len(after[len(before):].splitlines())==8,'tile append')
    return a,b,inverse,(before,after)
def tile(matcher,prior,refs,proof,scope,pair):
    """Use only independently authenticated effective tile bytes. Missing evidence is never absence."""
    path=matcher.TILE
    need(path==TILE+'.iff' and scope.get('build') and scope.get('generation') and
         proof.get('scope')==scope and proof.get('path')==path and proof.get('effective') is True and
         isinstance(prior,bytes) and proof.get('bytes')==prior and proof.get('sha256')==sha(prior),'tile binding')
    before,after=pair
    c,t,rows=matcher.table(prior)
    lines=[x.split('\t') for x in before.decode('latin1').splitlines()]
    base=[matcher.typed(r) for r in lines[2:]]
    if len(rows)==len(base)+8:
        matcher.compare(path,prior,refs[path])
        return 'reuse',{},{}
    need(c==lines[0] and t==lines[1] and rows==base,'unmatched prior tile')
    return 'append',{GAME+TILE+'.tab':after},{'data/'+GAME+path:prior}
def verify_forward(matcher,refs,prior,output):
    matcher.preserve(prior,output)
    matcher.compare(matcher.TILE,output,refs[matcher.TILE])
