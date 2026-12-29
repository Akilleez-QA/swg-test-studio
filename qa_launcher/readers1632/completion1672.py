"""Private projection of authenticated, lossless controller events from one run."""
from copy import deepcopy
import re

def completion1672(job, events, *, covered):
    # Studio verifies the original run and source lifetimes before this boundary.
    raw=deepcopy(events)
    out=dict(job=deepcopy(job),complete=False,events=raw,issue=None)
    def require(ok,field):
        if not ok: raise ValueError(field)
    try:
        require(covered is True and type(raw) is list,'coverage')
        previous=0
        for e in raw:
            require(e['authoritative'] is True and type(e['ordinal']) is int and e['ordinal']>previous,'authority-order')
            previous=e['ordinal']
        def indices(k):return [i for i,e in enumerate(raw) if e['phase']==k]
        def one(k):
            values=indices(k)
            require(len(values)==1,k)
            return values[0]
        final=one('final')
        prior=[i for i in indices('removal') if i<final]
        require(bool(prior) and indices('removal')==prior,'removal')
        start=prior[-1]
        require(start<final<one('source')<one('roster')<one('cleared')<one('completed')<one('end')<one('tableBadge')<one('ended')==len(raw)-1,'boundaries')
        require(raw[one('cleared')]['remaining'] is False,'roster-clear')
        require(all(e['phase'] in ('removal','removed','prior','defeat','contributors') for e in raw[:start]),'earlier-dispatch')
        f=raw[final]
        rows=[e for e in raw[start:final] if e['phase']=='removed']
        require(len(rows)==1 and all(rows[0][k]==f[k] for k in ('tracked','deadGuy','slot')) and
                f['tracked']==f['deadGuy'] and re.fullmatch(r'auto_invasion\.spawn[1-9][0-9]*',f['slot']) and
                type(f['nextSlot']) is int and int(f['slot'].split('spawn')[1])<f['nextSlot'],'tracked')
        require(type(f['waves']) is int and type(f['current']) is int and f['waves']==f['current']>0,'wave')
        out.update(complete=True,events=raw[start:],earlier=raw[:start])
    except (KeyError,IndexError,TypeError,ValueError) as err:
        out['issue']=str(err)
    return out
