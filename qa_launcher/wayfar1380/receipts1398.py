"""Offline validators for authenticated host inputs. Never issue an action."""
from hashlib import sha256
import json
from math import dist, hypot, isfinite
import re
from paired import digest, need

WAY=('W1-1163','W2','wayfar1163')
ENT=('Controller-P13-367','W3','entertainer367')
SITE='entertainer-birth-1391'
def sha(raw):
    return sha256(raw.encode('ascii')).hexdigest()

def ident(x):
    return type(x) is str and re.fullmatch('[1-9][0-9]{0,18}',x) and 1<int(x)<2**63

def unique(pairs):
    need(len(pairs)==len(dict(pairs)))
    return dict(pairs)

def receipt(grant,files,operation,leaf='setup.json'):
    """The calling supervisor verifies signatures, admission, release and exact file custody."""
    need(operation in (WAY,ENT) and operation==(grant['case'],grant['tester'],grant['recipe']))
    need(leaf=='setup.json' or operation==ENT and leaf=='result.json')
    permit=files['request.permit']
    proof=files['creation.proof']
    p=permit.split('|')
    need(len(p)==12 and files['setup.used']==permit and sha(permit)==grant['request_sha'])
    need(p[:7]==['A766',*operation[1:],grant['actor'],grant['attempt'],grant['generation'],grant['native']])
    need(ident(p[3]) and all(digest(x) for x in (p[5],p[6],grant['birth'],grant['authorization_sha'])))
    need(p[4]!=p[7] and all(re.fullmatch('[0-9a-f]{32}',x) and int(x,16) for x in (p[4],p[7])))
    need(sha(proof)==p[11] and proof.split('|')==p[:11]+[grant['birth'],grant['authorization_sha']])
    need(all(re.fullmatch('[1-9][0-9]{0,12}',x) for x in p[8:11]))
    born,start,end=map(int,p[8:11])
    need(born==grant['created'] and 0<=start-born<=120000 and start<end==min(start+180000,grant['expires']))
    data=json.loads(files[leaf],object_pairs_hook=unique)
    need(type(data) is dict)
    at=data.get('observed_ms')
    need(type(at) is int and start<=at<end)
    base=dict(status='ready',recipe=p[2],actor=p[3],attempt=p[4],generation=p[5],nonce=p[7],
              request_sha=grant['request_sha'],observed_ms=at)
    need(all(data.pop(k,None)==v for k,v in base.items()))
    return data,start,at,end

def prior(grant,files):
    need(grant['lifeday']=='false' and grant['year_absent'] is True)
    need(set(files)=={'request.permit','creation.proof','setup.used','setup.json'})
    r,start,at,end=receipt(grant,files,WAY)
    need(set(r)==set('case_id scene controller sample_ms member selector active pending_seconds'.split()))
    need(r['case_id']==WAY[0] and r['scene']=='tatooine' and ident(r['controller'])
         and r['controller']!=grant['actor'] and type(r['sample_ms']) is int and start<=r['sample_ms']<=at)
    need(r['selector'] is None and r['active'] is False and type(r['member']) is bool)
    t=r['pending_seconds']
    need(type(t) is int and -1<=t<=730)
    # -1 covers a missing pending match only. Never certify an idle handler.
    return {k:r[k] for k in ('sample_ms','member','selector','active','pending_seconds')}

def terminal(grant,files):
    need(grant['exclusive_site']==SITE)
    r,start,at,end=receipt(grant,files,ENT)
    need(set(r)==set(('scene parent target actor_xyz world_xyz target_xyz target_world_xyz range '
                     'posture profession level solo specialty template fixture until_ms').split()))
    until=r['until_ms']
    need(type(until) is int and start<=until-30000<=at<until and end-until>=5000)
    need(r['scene']=='tatooine' and r['parent']=='0' and ident(r['target']) and r['target']!=grant['actor'])
    need(r['fixture']=='birth1391' and r['profession']=='entertainer_1a' and r['solo'] is True
         and type(r['posture']) is int and r['posture']==0 and type(r['level']) is int and r['level']==90
         and r['specialty']=='intEntertainer' and r['template']=='object/tangible/terminal/terminal_mission_entertainer.iff')
    num=lambda x:type(x) in (float,int) and isfinite(x)
    a,b,q,t=[r[k] for k in ('actor_xyz','world_xyz','target_xyz','target_world_xyz')]
    need(all(type(v) is list and len(v)==3 and all(map(num,v)) for v in (a,b,q,t)))
    need(dist(a,b)<=.001 and dist(q,t)<=.001 and hypot(b[0]-3528,b[2]+4804)<=2.5)
    need(abs(b[1]-t[1])<.5 and hypot(t[0]-b[0],t[2]-b[2]-3)<=.121
         and num(r['range']) and 0<r['range']<6 and abs(dist(b,t)-r['range'])<=.001)
    return r

def finish_bytes(grant,files,success):
    # Caller owns exclusive atomic publication. No retries or receipt reconstruction.
    need('terminal.done' not in files and 'result.json' not in files and type(success) is bool)
    r=terminal(grant,files)
    return '|'.join(('T1391',grant['request_sha'],sha(files['setup.json']),r['target'],
                     'done' if success else 'abort')).encode('ascii')

def cleanup(grant,files):
    r=terminal(grant,files)
    row,start,at,end=receipt(grant,files,ENT,'result.json')
    need(set(row)==set('fixture target child end absent map_visible'.split()))
    need(row['fixture']==r['fixture'] and row['target']==r['target'] and ident(row['child'])
        and row['child'] not in (grant['actor'],r['target']) and row['absent'] is True
        and row['map_visible'] is False and at>=receipt(grant,files,ENT)[2])
    reason=row['end']
    need(reason in ('done','abort','timeout','disconnect'))
    if reason in ('done','abort') and (reason=='done' or 'terminal.done' in files):
        before={k:v for k,v in files.items() if k not in ('terminal.done','result.json')}
        need(files['terminal.done'].encode('ascii')==finish_bytes(grant,before,reason=='done'))
    return reason

def direct_projection(p):
    """Only the observed process membership. No inference about a pending timer."""
    need(type(p) is dict and set(p)==set('enabled member selector active sample_ms elapsed_ms'.split()))
    need(p['enabled'] is False and p['selector'] is None and p['active'] is False)
    need(type(p['member']) is bool and type(p['sample_ms']) is int and p['sample_ms']>0)
    need(type(p['elapsed_ms']) is int and 0<=p['elapsed_ms']<180000)
    return p

def direct_prior(grant,files):
    """Use only with the direct disabled-state producer on a matched release."""
    need(grant['lifeday']=='false' and grant['year_absent'] is True)
    need(set(files)=={'request.permit','creation.proof','setup.used','setup.json'})
    r,start,at,end=receipt(grant,files,WAY)
    need(r.pop('case_id',None)==WAY[0] and r.pop('scene',None)=='tatooine')
    direct_projection(r)
    need(start<=r['sample_ms']<=r['sample_ms']+r['elapsed_ms']<=at<end)
    return r
