"""Offline GU19.6-016 CSTB matching. No file discovery, load order selection or gameplay."""
from struct import unpack_from
from talus1701 import crc,need,sha
PATH='misc/object_template_crc_string_table.iff'
LIST='57819af99cc4ea6fbb99c0f47f15a33f3646555179e505dec82e3b54736e52ec'
ROLES=('client','fallback','generated')

def recipes(log):
    need(type(log) is bytes and sha(log)==LIST,'P14-961 check.log digest')
    result=[]
    for line in log.decode('ascii').splitlines():
        if not line.startswith('0x'):continue
        key,draft,_,crafted=line.split()
        need(crc(draft)==int(key,16),'draft CRC '+key)
        result.append(dict(draftCrc=key,draft=draft,craftedCrc=f'0x{crc(crafted):08x}',crafted=crafted))
    need(len(result)==13,'P14 list size')
    return result

def index(data):
    # Read-only CSTB/0000, same canonical order and offsets as P09-937.
    need(type(data) is bytes and 24<=len(data)<=32000000,'CSTB bytes')
    pos=0
    def take(n):
        nonlocal pos
        start=pos
        pos+=n
        need(pos<=len(data),'CSTB truncated')
        return data[start:pos]
    for kind in (b'CSTB',b'0000'):
        need(take(4)==b'FORM' and int.from_bytes(take(4),'big')==len(data)-pos and take(4)==kind,'CSTB form')
    def chunk(tag):
        need(take(4)==tag,'CSTB chunk '+tag.decode())
        return take(int.from_bytes(take(4),'big'))
    count=chunk(b'DATA')
    need(len(count)==4,'CSTB count')
    n=int.from_bytes(count,'little')
    keys,offsets,names=chunk(b'CRCT'),chunk(b'STRT'),chunk(b'STNG')
    need(pos==len(data) and 0<n<=500000 and len(keys)==len(offsets)==4*n,'CSTB shape')
    by_key,by_name={},{}
    previous=-1
    cursor=0
    for i in range(n):
        key=unpack_from('<I',keys,4*i)[0]
        need(key>previous and unpack_from('<I',offsets,4*i)[0]==cursor,'CSTB order/offset '+str(i))
        end=names.find(b'\0',cursor)
        need(end>cursor,'CSTB string '+str(i))
        name=names[cursor:end].decode('latin1')
        need(name not in by_name,'duplicate CSTB name')
        by_key[key]=name
        by_name[name]=key
        cursor=end+1
        previous=key
    need(cursor==len(names),'CSTB trailing names')
    return by_key

def inspect_role(role,data,rows):
    try: names=index(data)
    except ValueError as e:raise ValueError(role+' '+str(e)) from e
    scoped={r[k]:int(r[k+'Crc'],16) for r in rows for k in ('draft','crafted')}
    for key,name in names.items():
        normalized=name.replace('\\','/').lower()
        if normalized in scoped:
            need(name==normalized and key==scoped[normalized],role+' conflicting alias '+normalized)
    for name,key in scoped.items():
        need(names.get(key)==name,f'{role} 0x{key:08x} expected {name} actual {names.get(key)!r}')
    return len(names)

def match1727(log, supplied, approved, authenticate=None):
    """Caller provides independently approved origins and optional authenticated winner receipt."""
    rows=recipes(log)
    need(type(approved) is dict and type(supplied) is dict,'package')
    need(set(supplied)<=set(ROLES) and set(approved)<=set(ROLES),'role')
    provenance={}
    missing=[]
    for role in ROLES:
        blob=supplied.get(role)
        pin=approved.get(role)
        if blob is None or pin is None:
            missing.append(role+('.bytes' if blob is None else '.approval'))
            continue
        need(type(blob) is dict and type(pin) is dict,role+' record')
        need(blob.get('path')==pin.get('path')==PATH,role+' path')
        origin=pin.get('origin')
        need(type(origin) is str and origin.strip() and blob.get('origin')==origin,role+' origin')
        data=blob.get('data')
        need(type(data) is bytes,role+' bytes')
        digest=sha(data)
        need(digest==pin.get('sha256'),role+' digest '+digest)
        total=inspect_role(role,data,rows)
        provenance[role]=dict(origin=origin,path=PATH,sha256=digest,entries=total)
    if 'generated' in provenance and 'fallback' in provenance:
        need(provenance['generated']['origin']!=provenance['fallback']['origin'],'same server origin')
    effective={'client':None,'server':None}
    if authenticate is not None:
        # Callback returns a trusted receipt scoped by host to this attempt and build.
        receipt=authenticate()
        need(type(receipt) is dict,'winner receipt')
        for side,allowed in [('client',('client',)),('server',('generated','fallback'))]:
            observed=receipt.get(side)
            if observed is None:continue
            need(type(observed) is dict and observed.get('role') in allowed,side+' winner role')
            role=observed['role']
            if role not in provenance:continue
            for key in ('origin','path','sha256'):
                need(observed.get(key)==provenance[role][key],side+' winner '+key)
            effective[side]=role
    for side,value in effective.items():
        if value is None:missing.append(side+'.winner')
    return dict(halo_02=next(r for r in rows if r['draftCrc']=='0x5685fe23'),
                mappings=rows,provenance=provenance,effective=effective,missing=missing)
