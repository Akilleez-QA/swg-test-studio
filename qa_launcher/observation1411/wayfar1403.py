"""One disabled prior. No event commands or UI operations."""
import json,time
import receipts1398 as r
from fresh_exchange import NATIVE,_ms
from swg_test_studio.pull_board import require
def projection(p):
    r.need(set(p)==set('sample_ms member selector active pending_seconds'.split()) and type(p['member']) is bool
        and type(p['pending_seconds']) is int and -1<=p['pending_seconds']<=730 and type(p['sample_ms']) is int
        and p['selector'] is None and p['active'] is False)
    return p
def run(task,peer,exchange,record):
    x=exchange
    t=x._ticket
    r.need(peer.matched_clocks==2 and x._phase=='setup' and (t['id'],t['tester'],t['recipe'])==r.WAY
           and task['id']==t['id'] and task['scope']==t['authorization_sha'] and task['attempt']==t['attempt'])
    x._phase=None
    grant=dict(case=t['id'],tester=t['tester'],recipe=t['recipe'],actor=x._actor,attempt=t['attempt'],
        generation=t['generation'],native=NATIVE,birth=x._creation_sha,authorization_sha=t['authorization_sha'],
        created=x._created,expires=t['expires']*1000,request_sha=x.request_sha,lifeday='false',year_absent=True)
    until=min(_ms()+30000,x._end)
    while _ms()<until:
        r.need(peer.quiet())
        data,used=x._call("poll","setup")
        if data is None:
            r.need(not used)
            time.sleep(.25)
            continue
        files=json.loads(data,object_pairs_hook=r.unique)
        r.need(used and peer.quiet() and files['request.permit']==files['setup.used']==x._permit
            and files['creation.proof']==x._proof and len(files)==4)
        raw=files['setup.json']
        d=json.loads(raw,object_pairs_hook=r.unique)
        r.need(type(d['observed_ms']) is int and x._start<=d['observed_ms']<=_ms()<x._end)
        if d['status']=='hold':
            reason=d.pop('reason')
            r.need(d==dict(status='hold',recipe=t['recipe'],actor=x._actor,attempt=t['attempt'],generation=t['generation'],
               nonce=x._nonce,request_sha=x.request_sha,observed_ms=d['observed_ms']))
            labels={'wayfar-'+i for i in 'area unloaded marker missing list token once scope planet distinct year state drift'.split()}
            x.hold='setup-hold-'+(reason if reason in labels else 'unknown')
            x.setup_sha=r.sha(raw)
            return dict(issue=x.hold)
        p=projection(r.prior(grant,files))
        x.setup_sha=r.sha(raw)
        x.hold=None
        return dict(prior=p,issue=None)
    raise ValueError('prior unavailable')
