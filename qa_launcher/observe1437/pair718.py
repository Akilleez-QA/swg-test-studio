"""Compare raw host payloads only after Studio verifies all signed envelopes."""
from hashlib import sha256
import re,math
def seal(s):
    return sha256(s.encode()).hexdigest()
def require(ok,key):
    if not ok: raise ValueError(key)
def compare(request,actor,lo,hi,created,prior,after,released):
    require(re.fullmatch('[a-f0-9]{64}',request) and int(request,16)>0 and 0<lo<hi,'request')
    left,right=prior.split('|'),after.split('|')
    require(len(left)==len(right)==32,'shape')
    require(left[:4]==['718','prior',request,'-'] and right[:4]==['718','after',request,seal(prior)],'link')
    require(lo<=int(left[4])<int(right[4])<hi,'window')
    ids=left[5:10]
    p,cd,b,t,w=ids
    require(ids==right[5:10] and p==actor,'identity')
    tag,egg,device,beast,target=created.split('|')
    require(tag=='created' and [device,beast,target]==ids[1:4],'creation')
    require(len(set(ids+[egg]))==6 and all(re.fullmatch('[1-9][0-9]*',x) and 1<int(x)<2**63 for x in ids+[egg]),'distinct')
    require(released.split('|')==['released',request,seal(after),*ids],'retirement')
    for row in (left,right):
        require(row[10:14]==['28','27','27','28'] and math.isfinite(float(row[16])),'levels')
        require(row[17:21]==['0','false','0','0'] and row[22]=='false','modifiers')
        require(re.fullmatch('[0-9]{1,9}',row[21]) and row[21]==left[21],'rate')
        require(all(0<=float(x)<190 for x in row[23:25]) and int(row[25])>1,'eligibility')
        require(row[26:28]==['true','false'],'beast')
    require(left[14:16]==['0','0'] and left[28:]==['false','-1','null',''],'clean')
    require(right[28]=='true' and int(right[29])>0 and right[30] in (p,b),'death-credit')
    hits={}
    for item in right[31].split(','):
        unit,damage=item.split(':')
        require(unit in (p,b) and unit not in hits and int(damage)>0,'attacker')
        hits[unit]=int(damage)
    require(hits.get(p)==int(right[29]) and right[30] in hits,'individual')
    expected=181*max(1,int(left[21]))
    require(expected<2**31 and [int(x) for x in right[14:16]]==[expected,expected],'linked-xp')
    return dict(delta=expected,owner_damage=hits[p],loyalty=(left[16],right[16]),status='consistent payloads only')
