"""Private four-field starter receipt, scoped to one authenticated fresh job."""
import json
import os
import re
import stat

from .selector1591 import bound
from .bind1597 import character_binding

def check(ok,field):
    if not ok:
        raise ValueError('starter-'+field)

def binding(ticket,job,plan,features=None):
    check(job['spec']==plan and job['bindings']=={'actor':ticket['slot']}
          and all(job[k]==ticket[k] for k in
                  ('id','attempt','tester','recipe','generation','authorization_sha'))
          and job['baseline']['build']==ticket['build'] and job['baseline']['setup']==ticket['setup']
          and job['plan']['expires']==ticket['expires'],'signed-plan')
    v=bound(ticket,plan)
    check(v is not None,'tuple')
    return character_binding(ticket,plan,v,features)

def record(ticket,selected,attempt,actor,starter,template):
    check(attempt==ticket['attempt'] and starter==selected['starter']
          and template==selected['template'],'capture')
    check(type(actor) is str and re.fullmatch('[1-9][0-9]{0,18}',actor) and 1<int(actor)<2**63,'actor')
    return dict(attempt=attempt,actor=actor,starter=starter,template=template,
                slot=ticket['slot'],authorization_sha=ticket['authorization_sha'],
                generation=ticket['generation'],recipe=ticket['recipe'])

LEAF='starter1607.json'

def retain(fd,ticket,selected,exclusive):
    # Directory descriptor is already held by the normal operator.
    def capture(attempt,actor,starter,template):
        value=record(ticket,selected,attempt,actor,starter,template)
        try:
            exclusive(fd,LEAF,value)
        except (OSError,ValueError) as exc:
            raise OSError('starter-storage') from exc
        return True
    return capture

def recover(fd,ticket,job,actor,fingerprint):
    # Caller must supply authenticated job from q.birth/current and same private root.
    b=dict(job['birth'])
    digest=b.pop('creation_receipt_sha')
    check(digest==fingerprint([job['authorization_sha'],b,job['member'],job['generation'],job['serial']])
          and b['status']=='created' and b['roster_confirmed'] is True
          and b['attempt']==ticket['attempt']==job['attempt'] and b['slot']==ticket['slot']
          and job['bindings']=={'actor':ticket['slot']} and b['actor']=='actor_'+fingerprint(['object',actor])
          and all(ticket[k]==job[k] for k in ('generation','authorization_sha','tester','recipe','id')),
          'birth')
    setup=job['spec']['setup']
    selected=dict(starter=bound(ticket,job['spec']),template=setup['playerTemplate1597'])
    expected=record(ticket,selected,ticket['attempt'],actor,selected['starter'],selected['template'])
    raw=json.dumps(expected,separators=(',',':'),sort_keys=True).encode('ascii')+b'\n'
    with os.fdopen(os.open(LEAF,os.O_NOFOLLOW|os.O_RDONLY|os.O_NONBLOCK,dir_fd=fd),'rb') as stream:
        st=os.fstat(stream.fileno())
        check(stat.S_ISREG(st.st_mode) and stat.S_IMODE(st.st_mode)==0o600 and st.st_nlink==1
              and st.st_uid==os.geteuid() and st.st_size==len(raw)
              and stream.read(len(raw)+1)==raw and
              os.path.samestat(st,os.stat(LEAF,dir_fd=fd,follow_symlinks=False)),'receipt')
    return expected

def verify_character(receipt,setup):
    """Only after Studio has authenticated the setup receipt for this job."""
    check(setup['status']=='ready' and all(setup[k]==receipt[k] for k in
          ('generation','recipe','attempt','actor')),'setup')
    from .bind1597 import players1597
    row=players1597()[receipt['template']]
    expected=dict(template=row['template'],species=row['speciesCode'],
                  gender=row['genderCode'],race=row['raceCode'])
    for side in ('before','after'):
        current=setup['profession1583']['context'][side]['character']
        for k,v in expected.items():
            check(type(current.get(k)) is type(v) and current[k]==v,side+'-'+k)
    return receipt['starter']
