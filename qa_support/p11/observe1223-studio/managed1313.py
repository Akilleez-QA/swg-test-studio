"""Inactive P11-only adapter for the measured Studio distribution."""
import time
from dispatch import need
import intake1222 as intake
from supervisor1223 import operate1223

def offered(state,role,now):
    need(role=='W2' and intake.WHO==role and not state.get('paused') and not state.get('fault'),'operator')
    row=state['fresh766'][intake.CASE]
    need(row['id']=='Controller-P11-292' and row['recipe']=='guild292' and row['tester']==role
         and row['spec']['actors']==2 and row['spec']['ordinary'] is True
         and row['spec']['fresh'] is True and row['interaction']['owners']==dict(actor=role,partner=role)
         and row['plan']['kind']=='protocol' and row['plan']['designated']==role
         and row['version']==2 and row['serial']==1 and row['status']=='assigned'
         and row['stage']=='offered' and row['started'] is None and not row['events']
         and row['action'] is row['driver_active'] is False and not row.get('pending')
         and not {'birth','births','report','exit'} & row.keys()
         and row['generation']==state['realm']['generation']
         and row['issued']<=state['now']<=now<min(row['deadline'],row['plan']['expires'])
         and set(row['bindings'])=={'actor','partner'} and len(set(row['bindings'].values()))==2,'pair')
    return row

def launch(root):
    # No tester selector or host supplied by an invocation.
    from qa_launcher import managed
    import beta264
    role,key=managed.select(root)
    need(role=='W2' and intake.RELEASE is not None,'inactive')
    ctx=root,role,key
    def current():
        state=beta264.snapshot(*ctx)
        now=int(time.time())
        row=offered(state,role,now)
        intake.check(root,dict(state,now=now),row)
        return row
    j=current()
    need(input('W1 pair prefix, or Return to cancel: ').strip()==j['attempt'][:10] and j==current(),'offer')
    # begin revalidates inside the exclusive board transaction.
    return operate1223(ctx,j['attempt'])
