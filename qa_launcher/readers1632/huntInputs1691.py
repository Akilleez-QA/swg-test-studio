"""Offline source and retained byte mapping only. No deployment or host queries."""
import hashlib,re
G='sku.0/sys.server/compiled/game/'
H=G.replace('server','shared')
M=G+'datatables/item/master_item/'
C=G+'datatables/mob/creatures.tab'
S=H+'datatables/collection/collection.tab'
L=G+'script/library/loot.java'
A=G+'script/systems/collections/consume_loot.java'
REVS={'904':'2f7d97c85d47a1b8d2315fdfefca996d6e94fd35','908':'001dfed9b8b084ba1c322ebf745d80039330dc27','909':'4bda53e196811f922179a9076032dac7d79d5e3b','910':'6447975dea24fb610f8236adbe1b5bb62e17e00b'}
def need(test,why):
    if not test:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def oid(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def read(p,h):
    b=p.read_bytes()
    need(sha(b)==h,p.name+' hash')
    return b
def one(b,k,i=0):
    rows=[l for l in b.splitlines()[2:] if l.split(b'\t')[i]==k.encode()]
    need(len(rows)==1,'unique '+k)
    return rows[0]
def route(b):
    return b[b.index(b'private static boolean addScavenger'):b.index(b'public static int getCashForLevel')]
def project(*, pub, target, idx, tables, slots, source, creatures, later, blob, tree, item_sources):
    """Use independently verified publication bytes and compiled tables only.

    pub and item_sources map relative source paths to bytes. blob(path)
    and tree(revision,path) refer to the same verified source checkout.
    idx is the effective file index. Missing entries stay unresolved.
    """
    result=dict(tickets={},unindexed=[])
    need(oid(later)=='8ad4b7024cf539518ea28fe63b01bf64776c5bbf','787')
    result['git']={k:oid(v) for k,v in [(S,source),(C,creatures),(L,pub[L]),(A,pub[A])]}
    for n,part in zip(REVS,route(pub[L]).decode().split('&& rollScavengerPart')[:-1]):
        mobs=re.findall(r'case "(\w+)":',part)
        scene=re.search(r'"(\w+)".equals\(getCurrentSceneName',part)[1]
        chance,key=re.findall(r'rollScavengerPart\(target, inv, "(\w+)", "(\w+)"',route(pub[L]).decode())[len(result['tickets'])]
        row=dict(commit=REVS[n],scene=scene,sceneInRetainedTarget=scene in target['scenes'],creatures={},chance=chance,key=key)
        row['scope']={'909':'outdoor','910':'object/building/general/bunker_warren_01.iff'}.get(n,'scene')
        for mob in mobs:
            raw=one(creatures,mob)
            need(raw==one(later,mob),'787 drift '+mob)
            fields=raw.decode('latin1').split('\t')
            row['creatures'][mob]=dict(level=int(fields[1]),difficulty=fields[6],template=fields[13],rowSHA256=sha(raw))
        for name,t in tables.items():
            path=M+name+'.tab'
            line=one(pub[path],key)
            need(line==one(item_sources[path],key),'U1662 '+key)
            compiled=t.row(key);cells=line.decode('latin1').split('\t')
            if name=='master_item':
                need(cells[1]==compiled['template_name'] and cells[10]==compiled['scripts']=='systems.collections.consume_loot,object.autostack',key)
                row['template']=cells[1]
            else:
                need(cells[3]==compiled['objvars'],'binding '+key)
                prefix='string:collection.slotName=eow_scavenger_hunt:'
                need(cells[3].startswith(prefix),key)
                slot=cells[3][len(prefix):]
        entry=one(source,slot,3).decode('latin1').split('\t')
        (index,)=[i for i,r in enumerate(slots.raw) if r[3]==slot.encode()+b'\0']
        r=slots.raw[index]
        group=next(x[2][:-1] for x in reversed(slots.raw[:index]) if x[2]!=b'\0')
        need(group==b'eow_scavenger_hunt' and r[2]==b'\0','collection '+slot)
        row['collection']=group.decode()
        bit=int(entry[4])
        need(entry[5:8]==['-1','-1','clearOnComplete'] and int.from_bytes(r[4],'little')==bit and r[5]==r[6]==b'\xff'*4 and r[7]==b'clearOnComplete\0',slot)
        row.update(slot=bit,slotName=slot,field17Bit=bit-16000)
        template=row['template'];path=G+template[:-4]+'.tpf'
        data=pub[path] if path in pub else blob(path)
        shared=re.search(rb'sharedTemplate = "([^"]+)"',data)[1].decode()
        row.update(shared=shared,serverBlob=oid(data),sharedBlob=tree(REVS['910'],H+shared[:-4]+'.tpf'))
        result['tickets'][n]=row
        for k in [G+template,H+shared,C[:-4]+'.iff']:
            if 'data/'+k not in idx and k not in result['unindexed']:result['unindexed'].append(k)
    need(list(result['tickets'])==list(REVS),'ticket coverage')
    need([r['slot'] for r in result['tickets'].values()]==[22703,22707,22708,22704],'slot map')
    return result
