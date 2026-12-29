"""Project stock receiver evidence only from a verified supervisor snapshot.
The caller validates the matched scan implementation and seal, current actor,
ordered records, original W4 envelopes and prior transfer checkpoint first.
"""
from copy import deepcopy
from hashlib import sha256
import json


def project(grant, transcript, received, *, refused=None):
    def require(ok):
        if not ok:
            raise ValueError('pair-recipient-scan')

    def unique(pairs):
        result=dict(pairs)
        require(len(result)==len(pairs))
        return result

    require(type(transcript) is bytes and grant['ticket']=='SWG-1198'
            and grant['a']['recipe']=='give1198' and grant['b']['recipe']=='receive1198'
            and grant['a']['tester']==grant['b']['tester']=='W8')
    original=json.loads(transcript,object_pairs_hook=unique)
    require(all(original[k]==grant[k] for k in ('ticket','attempt','generation','build','a','b')))
    a,b=grant['a'],grant['b']
    peer=original['peer']
    ids=original['w4']['receive']['units']
    require(peer['bothOut'] is True and peer['departed']==peer['directB']==ids
            and ids==original['w4']['give']['units'] and len(set(ids))==len(ids)==3)
    proof=sha256(transcript).hexdigest()
    def check(r,phase,minimum):
        require(r['status']=='ready' and r['phase']==phase and r['proof']==proof
                and r['actor']==b['actor']==r['receiver'] and r['giver']==a['actor']
                and r['from']==a['bag'] and r['to']==b['bag'] and r['units']==ids
                and r['generation']==grant['generation'] and r['attempt']==grant['attempt']
                and r['recipe']==b['recipe'] and r['nonce']==b['session'] and r['request_sha']==b['requestSha']
                and type(r['observed_ms']) is int and minimum<=r['observed_ms']<grant['expiresAt'])
    check(received,'received',peer['at'])
    # These are the peer's original replicated recipient rows. The stock
    # receiver scan is required separately for all three runtime IDs.
    rows=deepcopy(peer['rows'])
    require([x['id'] for x in rows]==received['units'] and
            all(x['parent']==received['to'] and x['arrangement']==-1
                and x['present'] is True and x['ready'] is True for x in rows))
    require([r['key'] for r in rows]==['item_event_halloween_bat_pheromone_01_01',
             'item_event_halloween_spider_pheromone_01_01','item_event_halloween_trick_device_02_01']
            and all(type(r['charges']) is int and r['charges']==1 for r in rows[:2])
            and rows[2]['temporary'] is True and rows[2]['unique'] is True)
    out=dict(sender=received['from'],recipient=received['to'],attempt=received['attempt'],
             complete=True,a=[],b=rows)
    if refused is None:
        return dict(inventory=dict(out,at=received['observed_ms'],departed=list(ids),directB=list(ids)))
    check(refused,'refused',received['observed_ms'])
    require(refused['denial']=='unique-denied-null-three-originals')
    return dict(challenge=dict(out,at=refused['observed_ms'],targetBag=refused['to'],key=rows[2]['key'],
            heldThroughout=ids[2],normalStatic=True,spaceAvailable=True,ordinary=True,
            explicitDuplicateRefusal=True,attempts=1))
