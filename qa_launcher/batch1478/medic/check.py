from receipt import read
from pathlib import Path as P
import re
src=P('setup.inc').read_text()
ranks=re.findall('"expertise_me_[a-z_]+_[1-4]"',src)
assert len(set(ranks))==len(ranks)==17
assert src.count('create.object(')==src.count('static_item.createNewItemFunction(')==src.count('equip(w,s,')==1
assert 'm403Setup(' not in src and 'setWeapon' not in src and 'setSkill' not in src
assert 'getOwner(target)) || target.equals(getOwner(target))' in src and 'getOwner(n)) || n.equals(getOwner(n))' in src
assert 'm403Choose(s)' in src and 'pvpCanAttack(s,n)' in src
assert 'getEnhancedSkillStatisticModifierUncapped(s,accuracy)' in src
base=dict(actor='10',attempt='1'*32,generation='2'*64,nonce='3'*32,request_sha='4'*64)
binding=dict(base,lo=100,hi=200,role='W9')
msg=dict(base,recipe='medic404',observed_ms=150)
for reason in ('m404-site-site-exhausted','m404-arrival-cache-occupied','m404-cert','m404-owner-owner','m404-rank-17','m404-road-train-boxes','m404-proc-list','m404-weapon','m404-target-legal','ordinary-combat'):
 r=read(dict(msg,status='hold',reason=reason),binding)
 assert not r['setup'] and r['reason']==reason and not r['action']
ok=dict(msg,status='ready',profession='medic_1a',level=40,learned=17,proc=5,procActive=True,burst='me_burst_1',modKey='expertise_damage_weapon_2',staticKey='weapon_pistol_02_02',weaponType=2,certified=True,npcLevel=17,legalNpc=True,inRange=True,lineOfSight=True,isolated=True,weapon='11',npc='12',distance=1.5,positionDistance=3.,modBase=9,modTotal=9)
gun=base['request_sha']+'|11';npc=base['request_sha']+'|12'
assert read(ok,binding,gun,npc)==dict(setup=True,action=False,base=9,total=9,expected=10)
for bad in [dict(recipe='medic403'),dict(weaponType=1),dict(certified=1),dict(learned=16),dict(legalNpc=False),dict(npc='10'),dict(nonce='0'*32),dict(procActive=False),dict(observed_ms=200),dict(distance=float('nan')),dict(modKey='expertise_damage_weapon_1'),dict(actor='11')]:
 try:read(dict(ok,**bad),binding,gun,npc)
 except ValueError:pass
 else: raise AssertionError(bad)
for args in [(ok,dict(binding,role='W8'),gun,npc),(ok,binding,None,npc),(ok,binding,gun,None)]:
 try:read(*args)
 except ValueError:pass
 else:raise AssertionError('bad binding')
print('10 synthetic holds retained, 15 mismatches refused, unexpected bonus preserved, no action or verdict')
