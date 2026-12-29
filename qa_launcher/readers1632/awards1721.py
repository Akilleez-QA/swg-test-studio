"""Only authenticated rows from one retained W3 transition. No UI or promotion."""
from copy import deepcopy
SKILL='class_medic_phase1_04'
COMMAND='me_drag_1'
def awards1721(record,authenticate):
    out=dict(rows=None,counts=None,issues=[],ledger=[],matched=None)
    def need(ok,field):
        if not ok:raise ValueError(field)
    def check(field,expected,actual):
        if expected!=actual:out['issues'].append(dict(field=field,expected=expected,actual=actual))
    try:
        data=deepcopy(authenticate(record))
        rows=out['rows']=data['rows']
        job=data['job']
        need(all(job[k] for k in ('attempt','generation','build','actor','life','beforeDigest')),'binding')
        need(data['complete'] is True and data['gap'] is False,'coverage')
        need(type(rows)==list and len(rows)>=2,'boundary')
        phases=[r['phase'] for r in rows]
        need(phases[0]=='before' and phases[-1]=='after' and all(p in ('skillCall','inserted','provided','commandCall','written') for p in phases[1:-1]),'sequence')
        last=-1
        for r in rows:
            need(r['job']==job and r['authoritative'] is True,'owner')
            need(type(r['ordinal'])==int and last<r['ordinal'],'order')
            last=r['ordinal']
            need(type(r['count'])==int and type(r['present'])==bool,'command-read')
            if not r['present']:need(r['count']==0,'absent-count')
            if r['phase'] in ('provided','written','commandCall'):
                need(type(r['command'])==str and type(r['fromSkill'])==int,'command-origin')
            if r['phase'] in ('provided','skillCall','inserted'):need(type(r['skill'])==str,'skill-origin')
        target=[r for r in rows if (r['phase'] in ('skillCall','inserted') and r['skill']==SKILL)
                or (r['phase'] in ('provided','commandCall','written') and r['command']==COMMAND)]
        expected=['skillCall','inserted','provided','commandCall','written']
        out['counts']={k:sum(x['phase']==k for x in target) for k in expected}
        check('sequence',expected,[x['phase'] for x in target])
        for x in target:
            if x['phase']=='provided':check('provider',SKILL,x['skill'])
            if x['phase'] in expected[2:]:check('fromSkill',1,x['fromSkill'])
            check('count at '+str(x['ordinal']),int(x['phase']=='written'),x['count'])
        for r,level,earned in [(rows[0],9,0),(rows[-1],10,5)]:
            ledger=r['ledger']
            out['ledger'].append(ledger)
            need(all(type(ledger[k])==int for k in ('level','earned','freePoints')) and type(ledger['allocated'])==list,'ledger')
            check('level',level,ledger['level'])
            check('earned',earned,ledger['earned'])
            check('allocations',['expertise'],ledger['allocated'])
            check('remaining',earned,ledger['freePoints'])
            check('command presence',level==10,r['present'])
            check('references',int(level==10),r['count'])
        out['matched']=not out['issues']
    except (KeyError,ValueError,TypeError,IndexError) as exc:
        out['missing']=str(exc)
    return out
