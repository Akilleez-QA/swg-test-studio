"""Private offline byte adapter for input1714. No discovery or deployment access."""
import json
from talus1701 import table, sha, need

SOURCES = {
    'sender': ('CuiDragManager.cpp','fe57c05492336cd884098345cb5efd379ebe3c8e5c5b11d3bcdc3fe38b8a5b6f'),
    'receiver': ('Client.cpp','f15d5b00aa233df5e5c6c67f0cdca4dd626b1683be57d50a0a8d9def3cbe9112'),
    'loader': ('atmospheric_missile_launcher.java','d66eb76b28a9c840e55b07c8080a01f3771d16a98ad04f3950c81a26029837e4'),
    'setup915': ('compare915.java.inc','4c56ea12a52f38038250c5d89ed8a091f8f8e76b09d49b9b7eb3c5c993d6b9ae'),
    'supply995': ('supply995.java.inc','c1b4b4f1a4c6aab1284898d53f16fecbdfebbd881c7bf1920a0e35a8a7f63fd3')
}
SCHEMA = {
    'master_item':'02451054f7983059719ed0c8dcb9626c2e6590cd9aab00a332952fd57be6433a',
    'item_stats':'46a539bdc1ab817749d539bf79db89df7fe3d21e2c917cca968c629dd79779e4'
}
KEY = 'item_ground_air_launcher'

def rows1719(name, data):
    try:
        cols,kinds,rows = table(data)
    except ValueError as err:
        raise ValueError(name+' DTII '+str(err)) from err
    need(sha(json.dumps([cols,kinds],separators=(',',':')).encode())==SCHEMA[name],name+' schema')
    indices = [i for i,r in enumerate(rows) if r[0].strip().lower()==KEY]
    need(len(indices)==1,name+' launcher matches '+str(len(indices)))
    need(rows[indices[0]][0]==KEY,name+' noncanonical key')
    return [dict(zip(cols,rows[i])) for i in indices],indices[0]

def launcher1719(approved, supplied):
    """Trusted approval names one resolved origin per key. Supplied records carry bytes."""
    keys = set(SOURCES)|set(SCHEMA)
    for label,record in [('approved',approved),('supplied',supplied)]:
        need(type(record) is dict,label+' record')
        for field in ('generation','build'):
            v=record.get(field)
            need(type(v) is str and v.strip() and v==approved[field],label+' '+field)
        group=record.get('files')
        need(type(group) is dict,label+' files')
        for key in sorted(keys):
            need(type(group.get(key)) is dict,label+' '+key)
        need(set(group)==keys,label+' unexpected input')
    provenance={'generation':approved['generation'],'build':approved['build'],'files':{}}
    inputs={'rows':{},'loaded':{}}
    sources={}
    for key in sorted(keys):
        ref=approved['files'][key]
        got=supplied['files'][key]
        path=ref.get('path')
        origin=ref.get('origin')
        need(type(origin) is str and origin.strip() and got.get('origin')==origin,key+' winner origin')
        need(type(path) is str and path==got.get('path') and
             not set(path.split('/')).intersection({'','.','..'}),key+' winner path')
        data=got.get('data')
        need(type(data) is bytes and 0<len(data)<=16000000,key+' bytes')
        digest=sha(data)
        need(ref.get('sha256')==digest,key+' winner digest '+digest)
        trace={'path':path,'origin':origin,'sha256':digest}
        provenance['files'][key]=trace
        if key in SOURCES:
            filename,expected=SOURCES[key]
            need(path.split('/')[-1]==filename and digest==expected,key+' original source')
            sources[key]=digest
        else:
            need(path=='datatables/item/master_item/'+key+'.iff',key+' table path')
            inputs['rows'][key],trace['rowIndex']=rows1719(key,data)
            inputs['loaded'][key]=digest
    return {'inputs':inputs,'sources':sources,'provenance':provenance}
