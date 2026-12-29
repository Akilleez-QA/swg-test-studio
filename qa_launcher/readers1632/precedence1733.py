"""SWG-926/672/673. Match privately supplied DTII winners in one authenticated scope."""
from copy import deepcopy
from talus1701 import table, need, sha
from reference1733 import reference1733

PATH='datatables/appearance/appearance_table.iff'
JACKET='shared_jacket_lifeday_figrin_dan'
PUBLISHED={'serverdata':'2c2a78c3c1d4082e81d109e6cb1baf5d4a24abd89e51c0d46809e58a009a93b2',
           'client':'0becd5031afab7927dc14556d627c3d70e2d8c9664abb36a7b7cbcbf863597bc'}
ROLES=('serverdata','shared','client')

def token(v):
    return isinstance(v,str) and bool(v.strip())

def inspect_table(role,data,reference):
    try:cols,kinds,rows=table(data)
    except ValueError as e:raise ValueError(role+' DTII '+str(e)) from e
    need(len(cols)==21 and cols[0]=='Object Template Name' and len(set(cols))==21
         and kinds==['s']*21,role+' appearance schema')
    selected={}
    for i,row in enumerate(rows):
        key=row[0].strip().lower()
        if key not in reference and key!=JACKET:continue
        need(row[0]==key and key not in selected,role+' ambiguous '+key)
        selected[key]=(i,dict(zip(cols[1:],row[1:])))
    indices={}
    for key,expected in reference.items():
        need(key in selected,role+' missing '+key)
        need(list(expected)==cols[1:],role+' column order')
        indices[key],actual=selected[key]
        for col,cell in expected.items():
            need(actual[col]==cell,f'{role} {key} {col} expected {cell!r} actual {actual[col]!r}')
    jacket=selected.get(JACKET,(None,None))[1]
    if role=='client' or (role=='shared' and jacket is not None):
        need(jacket is not None,role+' missing '+JACKET)
        for col,cell in jacket.items():
            expected=(':block' if col.endswith((' Wookiee',' Ithorian')) else
                      'appearance/jacket_s48_f.sat' if col.startswith('Female ') else ':default')
            need(cell==expected,f'{role} {JACKET} {col} expected {expected!r} actual {cell!r}')
    return {'indices':indices,'jacket':jacket,'columns':cols[1:]}

def precedence1733(supplied,approved,reference,authenticate=None):
    """approved = {binding, files}. Studio independently verifies each origin and build."""
    need(type(reference) is dict and reference==reference1733() and
         all(type(row) is dict and len(row)==20 for row in reference.values()),'W5 reference')
    need(type(approved) is dict and type(supplied) is dict,'input')
    binding=approved.get('binding')
    need(type(binding) is dict and all(token(binding.get(k)) for k in ('attempt','build')),'scope')
    pins=approved.get('files')
    need(type(pins) is dict and set(pins)<=set(ROLES) and set(supplied)<=set(ROLES),'roles')
    result=dict(binding=deepcopy(binding),instance=None,server=None,client=None,verified=False,
                provenance={},missing=[])
    origins=set()
    for role in ROLES:
        rec,pin=supplied.get(role),pins.get(role)
        if rec is None or pin is None:
            result['missing'].append(role+('.bytes' if rec is None else '.approval'))
            continue
        need(type(rec) is dict and type(pin) is dict,role+' record')
        origin=rec.get('origin')
        need(token(origin) and origin==pin.get('origin') and origin not in origins,role+' origin')
        origins.add(origin)
        need(rec.get('path')==pin.get('path')==PATH,role+' path')
        data=rec.get('data')
        need(type(data) is bytes,role+' bytes')
        digest=sha(data)
        need(digest==pin.get('sha256'),role+' digest '+digest)
        metadata=inspect_table(role,data,reference)
        result['provenance'][role]=dict(role=role,origin=origin,path=PATH,sha256=digest,
            publishedExact=digest==PUBLISHED[role] if role in PUBLISHED else None,**metadata)
    if authenticate is not None:
        receipt=authenticate()
        need(type(receipt) is dict and receipt.get('binding')==binding,'winner scope')
        need(token(receipt.get('instance')),'precedence instance')
        result['instance']=receipt['instance']
        for side,allowed in [('server',('serverdata','shared')),('client',('client',))]:
            seen=receipt.get(side)
            if seen is None:continue
            need(type(seen) is dict and seen.get('role') in allowed,side+' role')
            actual=result['provenance'].get(seen['role'])
            if actual is None:continue
            for key in ('origin','path','sha256'):
                need(seen.get(key)==actual[key],side+' winner '+key)
            result[side]={k:actual[k] for k in ('role','origin','path','sha256')}
    for side in ('server','client'):
        if result[side] is None:result['missing'].append(side+'.winner')
    result['verified']=all(result[k] is not None for k in ('server','client'))
    return result
