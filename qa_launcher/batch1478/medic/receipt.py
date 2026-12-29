"""Offline medic404 projection. Call only after Studio validates the signed A766 envelope."""
import re,math
def require(ok,why):
 if not ok: raise ValueError(why)
def read(msg,bound,gun=None,target=None):
 require(type(msg) is dict and type(bound) is dict and bound.get('role')=='W9','role')
 require(msg.get('recipe')=='medic404' and msg.get('status') in ('ready','hold'),'status')
 for k,n in [('attempt',32),('generation',64),('nonce',32),('request_sha',64)]:
  require(type(msg.get(k)) is str and msg[k]==bound.get(k) and re.fullmatch('[a-f0-9]{%d}'%n,msg[k]) and int(msg[k],16)>0,k)
 require(msg['nonce']!=msg['attempt'],'distinct')
 require(type(msg.get('actor')) is str and msg['actor']==bound.get('actor') and re.fullmatch('[1-9][0-9]{0,18}',msg['actor']) and 1<int(msg['actor'])<2**63,'actor')
 require(type(msg.get('observed_ms')) is int and bound['lo']<=msg['observed_ms']<bound['hi'],'expired')
 if msg['status']=='hold':
  reason=msg.get('reason')
  require(type(reason) is str and re.fullmatch('[a-z0-9-]{1,48}',reason),'reason')
  return {'setup':False,'reason':reason,'action':False}
 expected=dict(profession='medic_1a',level=40,learned=17,proc=5,procActive=True,burst='me_burst_1',
   modKey='expertise_damage_weapon_2',staticKey='weapon_pistol_02_02',weaponType=2,certified=True,npcLevel=17,
   legalNpc=True,inRange=True,lineOfSight=True,isolated=True)
 for k,v in expected.items():require(type(msg.get(k)) is type(v) and msg[k]==v,k)
 for name,record in [('weapon',gun),('npc',target)]:
  i=msg.get(name)
  require(type(i) is str and re.fullmatch('[1-9][0-9]{0,18}',i) and 1<int(i)<2**63 and record==msg['request_sha']+'|'+i,name)
 require(len({msg['actor'],msg['weapon'],msg['npc']})==3,'overlap')
 for k in ('distance','positionDistance'):require(type(msg.get(k)) in (int,float) and math.isfinite(msg[k]) and msg[k]>=0,k)
 require(2.5<=msg['positionDistance']<=3.5,'position')
 for k in ('modBase','modTotal'):require(type(msg.get(k)) is int,k)
 return dict(setup=True,action=False,base=msg['modBase'],total=msg['modTotal'],expected=10)
