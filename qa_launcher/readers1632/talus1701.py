"""SWG-919. Match trusted offline DTII bytes only. Never probes a service."""
import hashlib,struct
TILE='datatables/buildout/talus/talus_3_6.iff'
WS=TILE[:-4]+'_ws.iff'
GUARD='datatables/npc/guard_spawner/guard.iff'
AREA='datatables/buildout/areas_talus.iff'
SCENE='datatables/buildout/buildout_scenes.iff'
PATHS=(TILE,WS,GUARD,AREA,SCENE)
REGION='@talus_region_names:talus_imperial_outpost'
EGG='object/tangible/poi/spawnegg/guard_spawnegg.iff'
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def crc(path):
    a=0xffffffff
    for c in path.encode('ascii'):
        a^=c<<24
        for _ in range(8):a=((a<<1)^(0x04c11db7 if a>>31 else 0))&0xffffffff
    return a^0xffffffff
def table(b):
    need(type(b) is bytes and len(b)<=16000000,'bytes')
    pos=0
    def take(n):
        nonlocal pos
        start=pos;pos+=n
        need(pos<=len(b),'truncated')
        return b[start:pos]
    for kind in (b'DTII',b'0001'):
        need(take(4)==b'FORM' and int.from_bytes(take(4),'big')==len(b)-pos and take(4)==kind,'form')
    def block(tag):
        need(take(4)==tag,'chunk')
        return take(int.from_bytes(take(4),'big'))
    names=block(b'COLS');types=block(b'TYPE');body=block(b'ROWS')
    need(pos==len(b) and names.endswith(b'\0') and types.endswith(b'\0') and len(body)>=4,'layout')
    cols=names[4:-1].decode('latin1').split('\0');kinds=types[:-1].decode('latin1').split('\0')
    need(len(cols)==len(kinds)==int.from_bytes(names[:4],'little') and all(kinds),'columns')
    n=int.from_bytes(body[:4],'little')
    need(n<=50000 and n*len(cols)<=1000000,'row-count')
    b=body;pos=4;rows=[]
    for i in range(n):
        row=[]
        for kind in kinds:
            k=kind[0]
            need(k in 'sphifbe','type')
            if k in 'sp':row.append(take(b.index(0,pos)-pos+1)[:-1].decode('latin1'))
            else:row.append(struct.unpack({'f':'<f','h':'<I'}.get(k,'<i'),take(4))[0])
        rows.append(row)
    need(pos==len(b),'trailing')
    return cols,kinds,rows
def typed(row):
    return [int(row[0]),int(row[1]),crc(row[2]),int(row[3])]+[struct.unpack('<f',struct.pack('<f',float(v)))[0] for v in row[4:11]]+row[11:]
def index(rows,key):
    matches=[i for i,r in enumerate(rows) if r[0]==key]
    need(len(matches)==1,'unique '+str(key))
    return matches[0]
def compare(path,data,reference):
    c,t,rows=table(data)
    header,kinds,src=reference
    need(c==header and t==kinds,'schema '+path)
    if path==GUARD:
        need(c[91]==REGION and c.count(REGION)==1 and [r[91] for r in rows if r[91]]==[r[91] for r in src if len(r)>91 and r[91]],'column-92')
        return [r[91] for r in rows if r[91]]
    if path==SCENE:return index(rows,'talus')
    if path==AREA:
        i=index(rows,'talus_3_6');r=rows[i]
        need(i<100 and r[1:5]==[-4096,2048,-2048,4096] and r[c.index('useOrigin')]==0 and
             not r[c.index('eventRequired')] and not r[c.index('requiredLoadLevel')],'origin-or-gate')
        return i
    need(len(set(r[0] for r in rows))==len(rows),'duplicate-id')
    need(sum(r[2]==crc(EGG) for r in rows)==(2 if path==TILE else 0),'egg-count')
    if path==WS:
        for oid in (4965638,9686028,9686029,9686030):
            ref,=[r for r in src if int(r[0])==oid]
            need(rows[index(rows,oid)]==typed(ref),'landmark '+str(oid))
    else:
        for ref in src[-8:]:
            actual=rows[index(rows,int(ref[0]))]
            need(actual==typed(ref),'patrol '+ref[0])
        need([r[0] for r in rows]==[int(r[0]) for r in src],'ordered-tile-ids')
    return [r[0] for r in rows]
def preserve(prior,forward):
    c,t,old=table(prior);cols,kinds,new=table(forward)
    need((c,t)==(cols,kinds) and new[:len(old)]==old and len(new)==len(old)+8,'prior drift')
def markers(scene,area):
    need(type(scene) is int and type(area) is int and 0<=scene<256 and 0<=area<100,'indices')
    return {str(k):str(k^((scene*100+area+1)<<48)) for k in (-919000007,-919000008)}
def match(refs,scope,verified):
    need(isinstance(scope,dict) and all(isinstance(scope.get(k),str) and scope[k] for k in ('generation','build')),'scope')
    proof=verified();values={};issues={}
    for path in PATHS:
        q=proof.get(path)
        if not q:issues[path]='unknown';continue
        if q.get('scope')!=scope or q.get('path')!=path or q.get('effective') is not True:
            issues[path]='unbound';continue
        data=q.get('bytes')
        if type(data) is not bytes or sha(data)!=q.get('sha256'):issues[path]='digest';continue
        try:values[path]=compare(path,data,refs[path])
        except ValueError as e:issues[path]=str(e)
    if TILE in values and WS in values and set(values[TILE])&set(values[WS]):issues[WS]='cross-tile-id'
    return dict(issues=issues,markers=None if issues else markers(values[SCENE],values[AREA]),
                roster=values.get(GUARD),sceneIndex=values.get(SCENE),areaIndex=values.get(AREA))

def references(repo):
    import subprocess
    def git(*args):
        return subprocess.check_output(['git','--no-lazy-fetch','--no-replace-objects','-C',repo,*args])
    rev='5588154f472836b76e57e0cb05794e1de01a4157'
    need(git('show','-s','--format=%T',rev).strip()==b'c7a48a55a100c74968d06ff28d64d6adbb4d9066','tree')
    refs={}
    for path in PATHS:
        root='sku.0/sys.'+('shared' if path in (AREA,SCENE) else 'server')+'/compiled/game/'
        lines=git('show',rev+':'+root+path[:-4]+'.tab').decode('latin1').splitlines()
        cols,types,*rows=[s.split('\t') for s in lines]
        refs[path]=cols,types,rows
    return refs
