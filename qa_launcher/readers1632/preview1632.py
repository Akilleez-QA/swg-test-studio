"""One passive Domestics draft/English preview join. No game commands or grants."""
from hashlib import sha256
from struct import unpack_from
import re

PINS={
 'serverDraft':'ec55b3833856cbca55239c7418b6712901a295801cfd6ec0b564c122890bc750',
 'sharedDraft':'c80bac99c05c499fb4f2ba393f221d68ea27708812e14cd8ecd4356ce0072fd7',
 'group':'acb5070b865fb7fc8220e6ea502a9bfd1d585df9324a858efffc4ab637879fab',
 'clientCRC':'2e1747528a01ab757264f9c85713b7cee8364830aa2e9f4bbbd25b54294dc20f',
 'labels':'2fd449fa36963f426220d2908f3419c94c009a41936d6b6bf67b3441cb20d5c1',
 'product':'042160fce5410269110c86673d6770bc19bb4938c8f06874c67ba514fa59d8cb',
 'descriptions':'50896c91a952b9c6e0fb3cec463996ea02119947194d48239e7470a08c96bb41'}
DRAFT,JEDI,SITH=0x4e690221,0x6cf180ef,0x3e2bfec5
PRODUCT='object/tangible/fishing/bait/shared_bait_synthetic.iff'
NATURAL={'fishing_bait_grub','fishing_bait_worm','fishing_bait_insect'}

def need(ok,field):
    if not ok:raise ValueError(field)

def strings(raw):
    n=unpack_from('<I',raw,9)[0]
    offset=13
    values={}
    for _ in range(n):
        i,_,size=unpack_from('<III',raw,offset)
        offset+=12
        need(i not in values,'duplicate-string')
        values[i]=raw[offset:offset+2*size].decode('utf-16le')
        offset+=2*size
    names={}
    for _ in range(n):
        i,size=unpack_from('<II',raw,offset)
        offset+=8
        key=raw[offset:offset+size].decode('latin1')
        offset+=size
        need(key not in names,'duplicate-key')
        names[key]=(i,values.pop(i))
    need(offset==len(raw) and not values,'stf-size')
    return names

def reference(inputs):
    for field,pin in PINS.items():
        raw=inputs.get(field)
        need(type(raw) is bytes and sha256(raw).hexdigest()==pin,'source-'+field)
    group=inputs['group']
    at=group.index(b'ROWS')+8
    n=unpack_from('<I',group,at)[0]
    cells=group[at+4:].rstrip(b'\0').decode('ascii').split('\0')
    need(len(cells)==2*n,'group-size')
    rows=list(zip(cells[::2],cells[1::2]))
    crc=inputs['clientCRC']
    hashes=crc.index(b'CRCT')+8
    offsets=crc.index(b'STRT')+8
    pool=crc.index(b'STNG')+8
    paths={}
    for at in range(unpack_from('>I',crc,hashes-4)[0]//4):
        code=unpack_from('<I',crc,hashes+4*at)[0]
        if code not in (DRAFT,JEDI,SITH):continue
        p=pool+unpack_from('<I',crc,offsets+4*at)[0]
        path=crc[p:crc.index(b'\0',p)].decode('ascii')
        need(code not in paths and rows.count(('craftFoodDessertGroupD',path.replace('/shared_','/')))==1,'grant')
        paths[code]=path
    need(len(paths)==3,'crc')
    draft=inputs['sharedDraft']
    need(b'sharedTemplate\0\1'+paths[DRAFT].encode()+b'\0' in inputs['serverDraft'] and
         b'craftedSharedTemplate\0\1'+PRODUCT.encode()+b'\0' in draft,'product-link')
    keys=re.findall(rb'craft_item_ingredients_n\0\x01([^\0]+)',draft)
    labels=strings(inputs['labels'])
    names=[labels[k.decode('ascii')][1] for k in keys]
    need(len(set(names))==len(names)==14,'labels')
    values=[unpack_from('<ii',draft,m.end()) for m in re.finditer(rb'value\0\x03 ',draft)]
    need(values==[(30,30),(160,160)],'metrics')
    need(b'detailedDescription\0\1\1item_d\0\1bait_synthetic\0' in inputs['product'],'description-link')
    desc=strings(inputs['descriptions'])
    number,description=desc['bait_synthetic']
    need(number==40 and 'durability and scent' in description and
         'exactly 250 Chum Bait in one stack.' in description,'description')
    return dict(paths=paths,labels=names,complexity=values[0][0],baseXP=values[1][0],
                description=description,natural={k:desc[k][1] for k in NATURAL})

def counts1632(entries):
    # PlayerObject.h m_draftSchematics, exact uint32 pair and signed int count.
    need(type(entries) is list and len(entries)<=50000,'draftMap')
    forward={713436630:DRAFT,598912059:JEDI,1902694929:SITH}
    result={k:0 for k in forward.values()}
    seen=set()
    for item in entries:
        need(type(item) is list and len(item)==3,'draftMap.row')
        server,shared,count=item
        need(all(type(i) is int and 0<=i<=0xffffffff for i in (server,shared))
             and type(count) is int and 0<count<2**31,'draftMap.types')
        need((server,shared) not in seen,'draftMap.duplicate')
        seen.add((server,shared))
        if server in forward or shared in result:
            need(forward.get(server)==shared,'draftMap.pair')
            result[shared]+=count
    return list(result.values())

def compare(inputs,record,*,authenticate):
    """authenticate returns one trusted private bundle, never a caller's pass flag."""
    ref=reference(inputs)
    data=authenticate(record)
    need(type(data) is dict,'unauthenticated')
    result=dict(grant=None,preview=None,examine=None,natural=None,issues=[])
    def issue(field,expected,actual):
        result['issues'].append(dict(field=field,expected=expected,actual=actual))
    job=data['job']
    for k in ('attempt','generation','actor','session','build'):
        need(type(job.get(k)) is str and job[k],'job-'+k)
    def sample(key):
        row=data.get(key)
        if type(row) is not dict:
            issue(key,'observed',None)
            return None
        for k in ('attempt','generation','actor','session','build'):
            if row.get(k)!=job[k]:
                issue(key+'.'+k,'same owner and session','unmatched')
                return None
        t=row.get('observed_ms')
        if not (type(t) is int and job['opened_ms']<=t<job['expires_ms']):
            issue(key+'.observed_ms','within assignment',None)
            return None
        return row
    def match(key,row,want):
        for field,expected in want.items():
            actual=row.get(field)
            if type(actual)!=type(expected) or actual!=expected:
                issue(key+'.'+field,expected,actual)
                return False
        return True
    # Effective client and server receipts are separate from the source files.
    if not match('effective',data.get('effective') or {},dict(PINS,serverGroup=PINS['group'],language='en')):
        return result
    a,b=sample('before'),sample('after')
    order=a and b and a['observed_ms']<b['observed_ms']
    if a and b and not order:issue('order','69 then 70','stale')
    if order:
        for label,row,level in [('before',a,69),('after',b,70)]:
            if not match(label,row,dict(template='trader_0a',level=level,complete=True)):break
            receipt=job.get(label+'Receipt')
            if not (type(receipt) is str and re.fullmatch('[0-9a-f]{64}',receipt) and
                    receipt!=job.get(('after' if label=='before' else 'before')+'Receipt') and
                    row.get('receipt')==receipt and row.get('phase')==job.get(label+'Phase')
                    and type(row.get('phase')) is str and row['phase']):
                issue(label+'.receipt','matching progression phase and digest',None)
                break
            try:counts=counts1632(row.get('draftMap'))
            except ValueError as e:
                issue(label+'.'+str(e),'complete combined CRC and quantity map',None)
                break
            result[label+'Counts']=counts
            if level==69 and counts[0]!=0:
                issue('before.synthetic',0,counts[0])
                break
            if level==70 and counts!=[1,1,1]:
                issue('after.counts',[1,1,1],counts)
                break
        else:result['grant']=True
    preview=sample('preview')
    if preview:
        if not order or preview['observed_ms']<=b['observed_ms']:
            issue('preview.order','after 70',None)
        elif result['grant'] and match('preview',preview,dict(receipt=job['afterReceipt'],sharedDraftCrc=DRAFT,
                draft=ref['paths'][DRAFT],product=PRODUCT,labels=ref['labels'],
                complexity=ref['complexity'],baseXP=ref['baseXP'],description=ref['description'])):
            result['preview']=True
    examine=sample('examine')
    if examine and match('examine',examine,dict(product=PRODUCT,description=ref['description'])):
        result['examine']=True
    natural=sample('natural')
    if natural:
        key=natural.get('item_d')
        if type(key)!=str or key not in NATURAL:issue('natural.item_d','observed natural bait key',None)
        elif match('natural',natural,dict(description=ref['natural'][key])):result['natural']=True
    return result
