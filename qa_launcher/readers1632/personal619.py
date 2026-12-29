"""Private projection only. Studio authenticates the original, ordered catch
boundaries and both identities before calling. No master or custody verdict."""
import math
import re
import struct

SPECIES = {'blackfish':1.08, 'blowfish':.36, 'bluefish':.72, 'faa':.72,
           'laa':.98, 'ray':.85, 'striped':.95}
PLANETS = 'corellia dantooine dathomir endor lok naboo rori talus tatooine yavin4'.split()
MINIMUM = {s+'_'+p:struct.unpack('>f',struct.pack('>f',n))[0]
           for s,n in SPECIES.items() for p in PLANETS}


def progress619(catch, before, after):
    """Rows are original personal619 snapshots. Missing keys stay unknown.
    Only the prior for arithmetic treats confirmed absence as zero.
    """
    result=dict(actorMatches=None, peerUnchanged=None, newPair=None)
    def valid_id(s):
        return type(s) is str and re.fullmatch('[1-9][0-9]{0,18}',s) and 1<int(s)<2**63
    if not all(type(x) is dict for x in (catch,before,after)):
        return dict(result,reason='missing-observation')
    ids=[catch.get(k) for k in ('actor','peer','fish')]
    pair=catch.get('pair')
    if not all(map(valid_id,ids)) or len(set(ids))!=3 or type(pair) is not str or pair not in MINIMUM:
        return dict(result,reason='ordinary-catch-binding')
    bits=before.get('lengthBits')
    for row in (before,after):
        if any(row.get(k)!=catch[k] for k in ('actor','fish','pair')) or row.get('error'):
            return dict(result,reason='subject-drift')
        if row.get('badgeKey')!='bdg_fishing_record_fish_'+pair:
            return dict(result,reason='pair-badge-key')
        if type(row.get('lengthBits')) is not int or row['lengthBits']!=bits or not 0<bits<2**31:
            return dict(result,reason='stored-length')
    length=struct.unpack('>f',struct.pack('>i',bits))[0]
    if not math.isfinite(length):
        return dict(result,reason='stored-length')
    result.update(actor=ids[0],fish=ids[2],pair=pair,length=length,qualifies=length>=MINIMUM[pair])
    for prefix in ('actor','peer'):
        def read(row):
            if row.get(prefix)!=catch[prefix] or row.get(prefix+'Error'):
                return None
            fields=[prefix+k for k in ('Present','Raw','Badge')]
            if not all(k in row for k in fields):
                return None
            present,raw,badge=(row[k] for k in fields)
            if type(present) is not bool or type(badge) is not bool:
                return None
            if (present and type(raw) is not int) or (not present and raw is not None):
                return None
            return present,raw,badge
        start,end=read(before),read(after)
        result[prefix+'Values']=(start,end)
        if start is None or end is None:
            result[prefix+'Issue']='incomplete-local-snapshot'
            continue
        if start[0] and not 0<=start[1]<=100:
            result[prefix+'Issue']='prior-out-of-range'
            continue
        if prefix=='peer':
            result['peerUnchanged']=start==end
            continue
        new=not start[2] and end[2]
        prior=start[1] if start[0] else 0
        expected=(False,None) if new else (True,min(100,prior+1))
        result.update(newPair=new,expected=expected,actorMatches=end[:2]==expected)
        if (new and not result['qualifies']) or (start[2] and not end[2]):
            result.update(actorMatches=None,actorIssue='inconsistent-badge-transition')
        elif result['qualifies'] and not start[2] and not end[2]:
            result['badgeIssue']='qualifying-grant-unconfirmed'
    return result
