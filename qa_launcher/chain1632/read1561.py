"""Only validated, ordered, same-station Trace1561 dictionaries. No game calls."""
from math import isfinite
K,A,M=['object/mobile/beast_master/bm_'+s+'.iff' for s in ('kliknik','acklay','mutated_acklay')]

def assess(rows, *, verify):
    # verify binds actual attempt, builds, ordinary status, no overrides,
    # session timing and effective row selections, plus original signed records.
    if verify(rows) is not True or len(rows)>3:
        return dict(step='scope',expected='bound ordinary chain',actual='unverified')
    last=None
    for i in range(1,4):
        def gap(field,expected,actual):
            return dict(session=i,step=field,expected=expected,actual=actual)
        if len(rows)<i:return gap('session','original observation',None)
        r=rows[i-1]
        def matches(k,v):return type(r.get(k)) is type(v) and r[k]==v
        required=dict(session=i,input=A if i==3 else K,one=5,two=4,three=5,converted=False,
                      c1=5,c2=4,c3=5,matched=3,eligible=True,applied=True)
        if last is not None:required['inputHash']=last
        for k,v in required.items():
            if not matches(k,v):return gap(k,v,r.get(k))
        for k in ('colorRow','threshold','roll','outputHash','saveRow','last','nextTime'):
            if type(r.get(k)) is not int:return gap(k,'integer',r.get(k))
        if not 1<=r['roll']<=100:return gap('roll','1..100',r['roll'])
        win=r['roll']<=r['threshold']
        if i<3 and not win:return gap('prerequisite roll','<= '+str(r['threshold']),r['roll'])
        if i==1:
            vals=[r.get(k) for k in ('before','after')]
            if not all(type(x) in (float,int) and isfinite(x) for x in vals) or vals[1]<=vals[0]:
                return gap('stat','positive gain',vals)
        saved=dict(output=(K,A,M)[i-1] if win else A,last=i if win else 2,
                   writtenHash=r['outputHash'],updated=True)
        if win:saved['previous']=i-1
        for k,v in saved.items():
            if not matches(k,v):return gap(k,v,r.get(k))
        last=r['writtenHash']
    return dict(eligible=True,roll=r['roll'],threshold=r['threshold'],success=win,
                submitted=r['output'],submittedHash=last,finalPersistence='requires independent readback')
