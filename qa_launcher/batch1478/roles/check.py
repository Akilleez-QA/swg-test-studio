"""Structural checks on the merged QA source. No identities or engine required."""
import re,sys
from pathlib import Path
s=Path(sys.argv[1]).read_text()
roles=['W'+str(n) for n in range(2,12)]
struct,legacy=re.findall(r'p\[1\].matches\("([^"]+)"\)',s)[:2]
assert set(re.findall('W[0-9]+',' '.join(roles)))==set(roles)
for role in roles+['W','w2','W1','W0','W01','W02','W12','W20','W111','W10 ','W-1','W9\n']:
 assert bool(re.fullmatch(struct,role))==(role in roles)
 assert bool(re.fullmatch(legacy,role))==(role in ('W2','W3','W7','W8'))
assert '("cache68imperial".equals(p[2])?"W11".equals(p[1]):p[1].matches(' in s
assert '("cache68imperial".equals(p[2])?"W11":p[2].startsWith("cache68")?"W7":"W2").equals(p[1])' in s
assert '("cache68imperial".equals(job[2])?"W11":"W7").equals(job[1])' in s
assert '("cache68imperial".equals(p[2])?"W11":"W7").equals(p[1])' in s
assert 'if("give1198".equals(p[2])||"receive1198".equals(p[2]))jedi501Require("W8".equals(p[1])' in s
p=s[s.index('private static String[] peer1468'):]
guards=['a766Runs.get(id)==r','raw.equals(j745Read(dir,"setup.used"))','Thread.holdsLock(a766Runs)','other==null,"1198-ambiguous"','!s.equals(peer)','p[4].equals(q[4])','p[5].equals(q[5])','!p[7].equals(q[7])','!p[11].equals(q[11])','a766Once(p[3],"pair.used",pin)','if(!other.containsKey("pairpin"))','pin.equals(j745Read(d,"pair.used"))','x==null && !java.nio.file.Files.exists(mate.resolve("cast.arm")','gifts1468.put(id,x)','"read.1.json"','supply1447(a,b,x);','ready1447(a,b,x);','a766Once(q[3],"setup.json"','a766Digest(proof)','text.equals(prefix+jedi501Seal','a766Once(p[3],"cast.used",text)','r.put("arm",text);a766Bound(s,r)','scan1447(b,to,x,true)','"read.2.json"','refusal1447(a,b,x);','"cast.json"','gifts1468.remove(id)']
def valid(src):
 pos=0
 for term in guards:
  i=src.find(term,pos)
  if i<0:return False
  pos=i+len(term)
 return all(src.count(x)==1 for x in ('supply1447(a,b,x);','refusal1447(a,b,x);'))
assert valid(p)
for term in guards:assert not valid(p.replace(term,''))
for term in ('supply1447(a,b,x);','refusal1447(a,b,x);'):assert not valid(p+term)
print('PASS role boundaries and',len(guards)+2,'adverse source mutations')
