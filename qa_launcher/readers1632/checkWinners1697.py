"""Run on the retained map, board reader and authorized closing archive only."""
import runpy,sys,json
from pathlib import Path
if not __debug__:raise RuntimeError('checks require assertions')
m=runpy.run_path(str(Path(__file__).with_name('winners1697.py')))
mapping,reader,archive=map(Path,sys.argv[1:])
mapping=mapping.read_bytes()
sha=m['digest']
assert sha(reader.read_bytes())=='629d8c48348079062dcf636e8df24bbcd6e00d82d6ea92f378d40f5ee263f162'
r=runpy.run_path(str(reader))
idx=r['scan'](archive)
scope={'build':'synthetic','generation':'offline'}
def project(rows):return m['winners1697'](mapping,scope,lambda:rows)
unknown=project({})
assert all(x['match'] is None for v in unknown.values() for x in v.values())
def chunk(tag,data):return tag+len(data).to_bytes(4,'big')+data
def form(data):return chunk(b'FORM',data)
def version(tag,*items):
    return form(tag+chunk(b'PCNT',len(items).to_bytes(4,'little'))+b''.join(chunk(b'XXXX',x) for x in items))
def server(shared):
    base=form(b'DERV'+chunk(b'XXXX',b'object/tangible/base/tangible_base.iff\0'))
    params=version(b'0011',b'sharedTemplate\0\1'+shared.encode()+b'\0',b'scripts\0\1\0\0\0\0')
    return form(b'TANO'+base+version(b'0004')+form(b'SWOO'+base+params))
def bind(side,path,b):
    return dict(side=side,path=path,scope=scope,complete=True,effective=True,bytes=b,sha256=sha(b))
allrows={}
tickets=json.loads(mapping)['tickets']
for ticket in m['MODELS']:
    item=tickets[ticket]
    path=item['template'];shared=item['shared']
    raw=r['read'](idx[shared])
    assert sha(raw)==m['CLOSING'][ticket]
    for side,k,b in [('server',path,server(shared)),('shared',shared,raw)]:
        row=bind(side,k,b)
        allrows[k]=row
        def test(x):return project({k:x})[ticket][side]
        assert test(row)['match'] is True
        for bad in [dict(complete=False),dict(effective=False),dict(scope={}),dict(path='wrong'),dict(sha256=''),dict(bytes=None)]:
            assert test(row|bad)['match'] is None
        assert test(bind(side,k,b[:-1]))['match'] is None
        other=tickets['904' if ticket=='908' else '908']['shared']
        crossed=server(other) if side=='server' else r['read'](idx[other])
        assert test(bind(side,k,crossed))['match'] is False
        if side=='shared':
            for field in (b'static_item_n',b'static_item_d',b'appearance/'):
                assert test(bind(side,k,b.replace(field,field.upper())))['match'] is False
        else:
            assert test(bind(side,k,b.replace(b'scripts\0\1',b'scripts\0\0')))['match'] is False
assert all(x['match'] is True for v in project(allrows).values() for x in v.values())
try:m['winners1697'](mapping+b' ',scope,lambda:allrows)
except ValueError:pass
else:raise AssertionError('map drift')
print('PASS 4 retained shared references, 4 synthetic server shapes, 8 unknowns, crossed links, bad fields and provenance')
