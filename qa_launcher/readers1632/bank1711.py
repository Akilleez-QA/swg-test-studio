"""P14-888 offline effective-input matcher. Caller supplies trusted retained data."""
import subprocess
from talus1701 import need,sha,table,typed,index,SCENE
REV='b38abea64888ab4f6be418d12c8eebab59195faf'
SERVER='sku.0/sys.server/compiled/game/'
SHARED=SERVER.replace('server','shared')
TILE='datatables/buildout/dathomir/dathomir_4_7.iff'
WS=TILE[:-4]+'_ws.iff'
AREA='datatables/buildout/areas_dathomir.iff'
CLASS='script/systems/spawning/spawner_patrol.class'
OLD='2ca4b4cf4b4472de475913cb5c33de98099181c9d26713d1424e2680af6ca855'
REF='d5e4c852e07c04a25286376e51ed90920555f50f9d2f33ea2fb856fc6d656bfc'
PATHS=(TILE,WS,AREA,SCENE,CLASS)
def references(repo):
    def git(*args):
        return subprocess.check_output(['git','--no-lazy-fetch','--no-replace-objects','-C',repo,*args])
    need(git('show','-s','--format=%T',REV).strip()==b'02567a7412b81ecb49e477eb49ba5f3bdb21d920','published tree')
    refs={}
    for path in PATHS[:-1]:
        root=SHARED if path in (SCENE,AREA) else SERVER
        b=git('show',REV+':'+root+path[:-4]+'.tab')
        cols,kinds,*rows=[l.split('\t') for l in b.decode('latin1').splitlines()]
        refs[path]=(cols,kinds,rows)
    return refs
def match_table(path,b,refs):
    cols,kinds,rows=table(b)
    c,t,src=refs[path]
    need((cols,kinds)==(c,t),'schema')
    if path==SCENE:return index(rows,'dathomir')
    if path==AREA:
        i=index(rows,'dathomir_4_7');r=rows[i]
        need(i<100 and r[1:5]==[-2048,4096,0,6144] and not r[c.index('useOrigin')]
             and not r[c.index('eventRequired')] and not r[c.index('requiredLoadLevel')],'area bounds or gate')
        return i
    ids=[r[0] for r in rows]
    need(len(ids)==len(set(ids)),'duplicate object')
    if path==TILE:
        need(len(rows)>=6,'published rows missing')
        for source in src:
            k=int(source[0])
            need(rows[index(rows,k)]==typed(source),'row '+str(k))
        need([k for k in ids if k in {int(r[0]) for r in src}]==[int(r[0]) for r in src],'relative order')
    for r in rows:
        if path==TILE and r[0] in (-888000001,-888000002):continue
        need('wod_lush_jungle_elder' not in r[12] and 'spider_nightsister_elder' not in r[12],'other bank source '+str(r[0]))
    return ids
def preserve(before,after,refs):
    c,t,old=table(before);cols,kinds,new=table(after)
    need((c,t)==(cols,kinds) and new==old+[typed(r) for r in refs[TILE][2][-2:]],'unrelated tile drift')
    match_table(TILE,after,refs)
def match(refs,scope,verified,approved_class=None):
    # approved_class is independently verified package output from the published
    # source or a reviewed cumulative equivalent. Never trust the observed hash as its own approval.
    need(isinstance(scope,dict) and all(isinstance(scope.get(k),str) and scope[k] for k in ('generation','build')),'scope')
    proof=verified()
    errors={};values={}
    scenes=proof.get('scenes')
    if not isinstance(scenes,(list,tuple)) or proof.get('scope')!=scope or proof.get('complete') is not True:
        errors['scenes']='unknown'
    elif scenes.count('dathomir')!=1:errors['scenes']='requires one Dathomir scene'
    for k in PATHS:
        q=proof.get(k)
        if not q:errors[k]='unknown';continue
        if q.get('scope')!=scope or q.get('effective') is not True or q.get('path')!=k:
            errors[k]='unbound';continue
        b=q.get('bytes')
        if type(b) is not bytes or sha(b)!=q.get('sha256'):errors[k]='digest';continue
        if k==CLASS:
            if sha(b)==OLD:errors[k]='legacy spawner lacks intPatrolLevel'
            elif b[:8]!=bytes.fromhex('cafebabe00000037') or b'intPatrolLevel' not in b:errors[k]='class or override mismatch'
            elif sha(b) not in (REF,approved_class):errors[k]='unverified compilation'
        else:
            try:values[k]=match_table(k,b,refs)
            except ValueError as e:errors[k]=str(e)
    if TILE in values and WS in values and set(values[TILE])&set(values[WS]):errors[WS]='cross-tile object collision'
    out=dict(issues=errors,markers=None,sceneIndex=values.get(SCENE),areaIndex=values.get(AREA))
    if not errors:
        i=values[SCENE]*100+values[AREA]
        need(i<25600,'scene index')
        out['markers']={str(k):str(k^((i+1)<<48)) for k in (-888000001,-888000002)}
    return out
