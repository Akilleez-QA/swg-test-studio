"""Passive join of existing Studio-authenticated paired catches. No IO or actions."""
from collections import Counter
from copy import deepcopy
if __package__:
    from .master1641 import observe1641
    from .personal619 import progress619
else:
    from master1641 import observe1641
    from personal619 import progress619


def join1648(record, *, authenticate, recipient):
    """One original grant and assignment. Trusted synchronous recipient bridge
    invokes W7 project1641 on this private envelope, never on a public summary.
    """
    d=authenticate(record)
    if type(d) is not dict or type(d.get('masterInput')) is not dict:
        raise ValueError('unverified-pair')
    m=d['masterInput']
    master=observe1641(record,authenticate=lambda source:m if source is record else None)
    # No outer verdict. Keep every independent component and its uncertainty.
    out=dict(master=master,personal=[],recipient=None,ordinal=None,issues=[])
    def issue(k,n,field,expected,actual,correction):
        out['issues'].append(dict(ticket=k,ordinal=n,field=field,expected=expected,
                                  observed=actual,owner='Studio/W1',correction=correction))
    actors=m.get('actors')
    rows=m.get('rows')
    if type(rows) is not list:rows=[]
    def matches(c,n):
        if type(n) is not int or not 1<=n<=len(rows) or type(c) is not dict:return False
        event=rows[n-1]
        return (type(event) is dict and event.get('real') is c.get('real') is True
                and type(actors) is list and len(actors)==2 and c.get('actor') in actors
                and c.get('peer') in actors and c['actor']!=c['peer']
                and type(c.get('caughtAt')) is int
                and all(k in c and type(event.get(k)) is type(c[k]) and event[k]==c[k]
                        for k in ('actor','fish','pair','caughtAt')))
    catches=d.get('catches')
    if type(catches) is not list:catches=[]
    indices=Counter(x['ordinal'] for x in catches if type(x) is dict and type(x.get('ordinal')) is int)
    fish=Counter(x['catchRow']['fish'] for x in catches if type(x) is dict and
                 type(x.get('catchRow')) is dict and type(x['catchRow'].get('fish')) is str)
    linked={}
    for event in catches:
        if type(event) is not dict:event={}
        n=event.get('ordinal')
        c=event.get('catchRow')
        valid=(matches(c,n) and indices[n]==1 and type(c.get('fish')) is str and fish[c['fish']]==1)
        # Missing master evidence does not invalidate an original local observation.
        ordinary=(type(c) is dict and c.get('real') is True and type(actors) is list
                  and len(actors)==2 and c.get('actor') in actors and c.get('peer') in actors
                  and c.get('actor')!=c.get('peer'))
        if ordinary:
            r=progress619(c,event.get('before619'),event.get('after619'))
        else:
            r=dict(actorMatches=None,peerUnchanged=None,newPair=None,reason='ordinary-catch-binding')
        part={k:v for k,v in r.items() if k not in ('actor','fish','pair')}
        part['ordinal']=n if valid else None
        out['personal'].append(part)
        if valid:
            linked[n]=c
        else:
            issue(619,None,'master-link','one original matching catch',None,
                  'Reconcile actor, peer, fish lifetime, pair and ordinal against the original master stream.')
        if r.get('actorMatches') is not True or r.get('badgeIssue') or r.get('peerUnchanged') is not True:
            cause=next((r[k] for k in ('reason','actorIssue','badgeIssue','peerIssue') if r.get(k)),None)
            field='actorMatches' if r.get('actorMatches') is not True else 'badgeIssue' if r.get('badgeIssue') else 'peerUnchanged'
            issue(619,part['ordinal'],field,True if field!='badgeIssue' else 'observed badge transition',
                  cause or r.get(field),'Inspect the original W5 before/after local values and badge reads on this catch.')
    for n in range(1,len(rows)+1):
        if n not in linked:
            issue(619,n,'personal','unique linked W5 sample',None,'Recover the original personal snapshot for this ordinal.')
    reservations=master['reservations']
    cut=d.get('recipient')
    if len(reservations)>1:
        issue(618,None,'reservations',1,len(reservations),'Keep original history and resolve the ambiguous scope without choosing a fish.')
        return out
    if reservations:
        n=out['ordinal']=reservations[0]
    elif type(cut) is dict and matches(cut.get('catchRow'),cut.get('ordinal')):
        # Independent newDirect can be measured while the master is unresolved.
        n=cut['ordinal']
    else:
        return out
    if type(cut) is not dict:
        issue(660,n,'recipient','original W7 cuts',None,'Recover original before, received and outcome cuts for this reservation.')
        return out
    c=cut.get('catchRow')
    if type(cut.get('ordinal')) is not int or cut['ordinal']!=n or not matches(c,n):
        issue(660,n,'recipient-link','reserved original ordinal and fish',False,
              'Match the signed W7 cuts to the reserved ordinal and original fish before any attribution.')
        return out
    prior=linked.get(n)
    if prior is not None and any(k in prior and (type(prior[k]) is not int or prior[k]!=c.get(k))
                                 for k in ('fishLife','selection')):
        issue(660,n,'lifetime','same original selection and fish life',False,
              'Resolve conflicting original lifetimes. Do not substitute another retrieval.')
        return out
    envelope={k:cut.get(k) for k in ('job','before','received','outcome','catchRow')}
    envelope.update(masterInput=m,masterResult=master,ordinal=n)
    try:
        report=recipient(deepcopy(envelope))
    except Exception:
        report=None
    if type(report) is not dict:
        issue(660,n,'projection','W7 projection',None,'Recover the original W7 reducer response from the trusted bridge.')
        return out
    out['recipient']={k:report.get(k) for k in ('newDirect','reserved','elusiveName','count','oneFish','issue')}
    if (not reservations or report.get('issue') is not None or report.get('oneFish') is not True
            or any(report.get(k) is not True for k in ('newDirect','reserved','elusiveName'))
            or type(report.get('count')) is not int or report['count']!=1):
        out['recipient']['oneFish']=None
        issue(660,n,report.get('issue') or 'recipient','one verified direct ELUSIVE fish',
              report.get('count'),'Check the same recipient and original complete, continuous inventory cuts at this field.')
    return out
