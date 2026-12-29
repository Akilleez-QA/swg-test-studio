"""Offline template mapping only. No discovery, host access or asset extraction."""
import hashlib,json
PIN='040873c9d632e6f4fd4a5b1f27fc28f3f216935d25ac1fc29b645b15d7e45206'
MODELS={'908':'eqp_datapad_s2','904':'con_gen_organic_hide_scaly',
        '909':'eqp_tool_datapad_s02','910':'eqp_comp_organic_rancortooth'}
CLOSING={'908':'0a8fde7224ee124400c17760cc40c89a00b8472e4382fcf4757105eb9524c58f',
         '904':'dcf1b00b656986c726893fa7b509e3eee59d67e79172e3c73b2a070d89061b9f',
         '909':'3e1d7c84177cc3a045467f578a3455e9d27a73af6413e5398b9e8c2622257f72',
         '910':'4d16fb45ec77f2ee7d28b1999512cc84192f5db1c27286a462cc3a9ad8bd032f'}
def digest(b):return hashlib.sha256(b).hexdigest()
def need(ok,name):
    if not ok:raise ValueError(name)
def chunks(b):
    pos=0
    while pos<len(b):
        need(len(b)-pos>=8,'header')
        end=pos+8+int.from_bytes(b[pos+4:pos+8],'big')
        need(end<=len(b),'size')
        yield b[pos:pos+4],b[pos+8:end]
        pos=end
def fields(b,root,child,base):
    need(type(b) is bytes and 12<=len(b)<=1048576,'bytes')
    need(b[:4]==b'FORM' and b[8:12]==root and int.from_bytes(b[4:8],'big')==len(b)-8,'root')
    for sub in (child,None):
        parts={}
        for tag,x in chunks(b[12:] if sub else b[4:]):
            need(tag==b'FORM' and len(x)>=4,'level')
            name=b'ver' if x[:4].isdigit() else x[:4]
            need(name not in parts,'duplicate-form')
            parts[name]=x
        need(set(parts)==({b'DERV',b'ver',sub} if sub else {b'DERV',b'ver'}),'forms')
        need(list(chunks(parts[b'DERV'][4:]))==[(b'XXXX',base+b'\0')],'base')
        pairs=list(chunks(parts[b'ver'][4:]))
        need(pairs and pairs[0]==(b'PCNT',(len(pairs)-1).to_bytes(4,'little')),'count')
        result={}
        for tag,x in pairs[1:]:
            key,sep,value=x.partition(b'\0')
            need(tag==b'XXXX' and key and sep and value and key not in result,'field')
            result[key]=value
        if sub:b=parts[sub]
    return result
def validate(ticket,row,side,data):
    need(ticket in MODELS and side in ('server','shared'),'mapping')
    if side=='server':
        f=fields(data,b'TANO',b'SWOO',b'object/tangible/base/tangible_base.iff')
        need(f.get(b'sharedTemplate')==b'\1'+row['shared'].encode()+b'\0','sharedTemplate')
        need(f.get(b'scripts')==b'\1\0\0\0\0','scripts')
    else:
        f=fields(data,b'STOT',b'SHOT',b'object/tangible/loot/creature_loot/collections/shared_base_collection.iff')
        for k,table in [(b'objectName',b'static_item_n'),(b'detailedDescription',b'static_item_d')]:
            need(f.get(k)==b'\1\1'+table+b'\0\1'+row['key'].encode()+b'\0',k.decode())
        need(f.get(b'appearanceFilename')==b'\1appearance/'+MODELS[ticket].encode()+b'.apt\0','appearanceFilename')
        cdf=b'\1clientdata/index/client_shared_index_1_23.cdf\0' if ticket=='904' else b'\0'
        need(f.get(b'clientDataFile')==cdf,'clientDataFile')
def winners1697(mapping,scope,verified):
    """verified supplies authenticated retained rows keyed by canonical logical path."""
    need(digest(mapping)==PIN,'A1691 map')
    need(type(scope) is dict and all(type(scope.get(k)) is str and scope[k] for k in ('build','generation')),'scope')
    rows=json.loads(mapping)['tickets']
    proof=verified()
    need(type(proof) is dict,'evidence')
    out={}
    for ticket in MODELS:
        row=rows[ticket]
        out[ticket]={}
        for side,path in [('server',row['template']),('shared',row['shared'])]:
            r=proof.get(path)
            status=out[ticket][side]={'path':path,'match':None,'reason':'winner-unknown'}
            if r is None:continue
            if not isinstance(r,dict) or r.get('scope')!=scope or r.get('side')!=side or r.get('path')!=path:
                status['reason']='crossed-binding';continue
            if r.get('effective') is not True or r.get('complete') is not True:
                status['reason']='unverified-precedence';continue
            data=r.get('bytes')
            if type(data) is not bytes or not data or digest(data)!=r.get('sha256'):
                status['reason']='missing-or-unmatched-bytes';continue
            status['sha256']=r['sha256']
            if side=='shared':status['closingExact']=digest(data)==CLOSING[ticket]
            try:validate(ticket,row,side,data)
            except ValueError as e:
                status.update(reason=str(e),match=False if str(e) in ('sharedTemplate','scripts','objectName','detailedDescription','appearanceFilename','clientDataFile','base') else None)
            else:status.update(reason=None,match=True)
    return out
