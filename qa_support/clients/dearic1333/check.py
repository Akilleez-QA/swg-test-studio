"""Offline source contract + independent frame oracle. No game or Java build."""
import math, re, struct
from hashlib import sha256
from pathlib import Path
root=Path(__file__).resolve().parent
code=(root/'dearic.inc').read_text()
bridge=(root/'planet.inc').read_bytes()
assert sha256(code.encode()).hexdigest()=='01b8740d1e0d6f653d6f764106db9757c3ec9108339f9f9ec9cdd510ef7ee365'
assert sha256(bridge).hexdigest()=='6df201800561133f3861dca178d820278d87aae25bb9a32c959548cb0ad040e9'
for src in (code,bridge.decode()):
    assert src.count('{')==src.count('}') and src.count('(')==src.count(')')
def values(k):
    return list(map(int,re.search(r'\b'+k+r'=\{([0-9,-]+)\}',code)[1].split(',')))
x,z,m=map(values,('x','z','moves'))
assert m==[34,26,16,26]
stops=[int(i) for i in re.findall(r'n==(\d+)',code.split('boolean d1335Stop')[1].split('}')[0])]
assert stops==[35,62,79,106]
def f(x):return struct.unpack('>f',struct.pack('>f',x))[0]
def target(n):
    for i,num in enumerate(m):
        if n<=num:return tuple(f(t[i]+(t[i+1]-t[i])*n/num) for t in (x,z))
        n-=num+1
    return 88,-3010
p=list(map(target,range(107)))
assert [p[i] for i in [0]+stops]==[(44,-3002),(88,-3010),(56,-3024),(70,-3040),(88,-3010)]
dist=[math.dist(a,b) for a,b in zip(p,p[1:])]
assert [i+1 for i,d in enumerate(dist) if d==0]==stops
assert max(dist)<=1.35 and math.dist(p[62],(425,-3000))+.12<400
print('102 moves + 4 stops',round(sum(dist),4),'m horizontal, peak',round(max(dist),6))
for needle in ['"W3".equals(p[1])','"dearic1194".equals(p[2])','isGod(s)','d1335Sweep','getHeightAtLocation','!isBelowWater','getGoodLocationAvoidCollidables','isInWorldCell','getCollidesWithObject','canSee(s,','getCreaturesInRange','d1335Quiet','sq<=2.25','b825Distance(w,want)<=.12','getLocomotion(s)==LOCOMOTION_STANDING','age>=0 && age<=max','jedi501Seal(prior)','d1335Receipt(dir,back,2000)','n==107','visibility\\":null','c838Proof(r,"read.107")']:
    assert needle in code,needle
assert code.count('warpPlayer(')==1 and code.count('data.getString(')==3
assert not re.search(r'getString\("(?!pin"|subject")|setLocation\(|setPosition\(|setObjVar\(|buildoutObjectId|sendSystemMessage\(',code)
assert code.index('c838Used(r,label,cmd)')<code.index('if(n==107)')<code.index('d1335Send(s,r,true)')
assert code.index('d1335Sweep(null')<code.index('a766Once(id,label,pin')
assert code.index('d1335Receipt(dir,back,2000)')<code.index('warpPlayer(')
assert code.index('d1335Sweep(s,getObjectCollisionRadius(s),prev,at')<code.index('c838Ready(r,label,fields)')
for n in range(1,108):
    old=sha256(('receipt-%d'%(n-1)).encode()).hexdigest()
    arm='A766|sha|nonce|'+old+'|'+str(n)
    assert all(arm!=other for other in [arm+'|return',arm.replace(old,'0'*64),arm.rsplit('|',1)[0]+'|'+str(n+1)])
