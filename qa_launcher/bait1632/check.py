"""Offline integrity check. Pass original draft, native source and separately reviewed QA fragment paths."""
import sys,re,json,hashlib
from pathlib import Path
def read(path,blob):
 data=Path(path).read_bytes()
 assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==blob
 return data.decode()
def verify(s,draft,cpp):
 slots=re.findall(r'ingredientType = (IT_\w+), ingredients = \[\s*\[name = "[^"]+" "[^"]+", ingredient = "([^"]+)", count = (\d+)',draft)
 assert len(slots)==draft.count('optional = false')==14
 labels=re.findall('"([^"]+)"',s.split('String[] type1632={')[1].split('};')[0])
 counts=[int(x) for x in s.split('int[] count1632={')[1].split('};')[0].split(',')]
 assert labels==[name for kind,name,n in slots]
 assert [i for i,(kind,_,_) in enumerate(slots) if kind=='IT_templateGeneric']==[3]
 assert all(kind=='IT_resourceClass' for i,(kind,_,_) in enumerate(slots) if i!=3)
 stack=cpp.split('int ManufactureSchematicObject::getRequiredComponentStackSize(')[1].split('\n}')[0]
 assert labels[3] in stack and 'object/draft_schematic/food/synthetic_bait.iff' in stack
 assert int(slots[3][2])==1 and counts==[int(n) if i!=3 else int(re.search(r'return (\d+);',stack)[1]) for i,(_,_,n) in enumerate(slots)]
 assert counts[3]==250 and sum(counts)-counts[3]==95
 order=list(map(int,re.search(r'for\(int i:new int\[\]\{([^}]+)',s)[1].split(',')))
 assert sorted(order)==[i for i in range(14) if i!=3] and order.index(2)<order.index(0)
 assert s.count('setCount(')==s.count('createObject(')==s.count('resource.create(')==1
 assert 'pickRandomNonDepeletedResource' not in s
 assert s.index('r.putIfAbsent("bait.once"')<s.index('getResourceTypes(')<s.index('r.putIfAbsent("bait.started.')<s.index('createObject(')
 for expr in ['"W5".equals(p[1])','"bait607".equals(p[2])','getLevel(s)==70','hasSchematic(s,','isResourceDerivedFrom(t,type1632[i])','remaining.remove(o.toString())','count==count1632[i]','a766Bound(s,r)','bag.equals(getContainedBy(o))','String.join(",",remaining).equals','a766Object(r,"bait.item."+i)']:
  assert expr in s,expr
 ids=[str(9000000000000000000+i) for i in range(30)]
 receipt=dict(actor=ids[0],bag=ids[1],items=[dict(slot=i,id=ids[2+i],type=None if i==3 else ids[i+16],count=n) for i,n in enumerate(counts)])
 size=len(json.dumps(receipt,separators=(',',':')))
 assert size<1400
 return size
if __name__=='__main__':
 draft=read(sys.argv[1],'bac96fd9bc25a3aee50a866870a62f0c916cee05')
 cpp=read(sys.argv[2],'1894295864c36c302c1c0224d5ef7faa3f2e88b7')
 s=Path(sys.argv[3]).read_text()
 print('Published inputs, class order, single intact stack, scoped source, inventory shape and private max bytes',verify(s,draft,cpp))
 for bad in ['"W5".equals(p[1])','isResourceDerivedFrom(t,type1632[i])','remaining.remove(o.toString())','getLevel(s)==70','count==count1632[i]','a766Bound(s,r)']:
  try:verify(s.replace(bad,'true'),draft,cpp)
  except AssertionError:continue
  raise AssertionError('unsafe source change passed')
 print('Six guard-removal checks passed')
