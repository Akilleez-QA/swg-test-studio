"""Offline adapter. Requires the actual approved desktop and C766 host services.
Does not own a credential, input backend, event controller or deployment.
"""
from paired import CLIENT,SERVER,need,digest,assess
from capacity1388 import summary
from desktop import isolate,foreground

def prepare(root,state,q,tester,surface,instance):
    need(tester=='W2')
    available=summary('W1',root,state,q,[tester])
    need(available.get(tester,{}).get('available') is True)
    m=q.pull.member_ok(root,state,tester)
    need(surface in m['surfaces'])
    control=q.pull.configure(state['setup'])['surfaces'][surface]
    locks=('surface:'+surface.casefold(),'input:'+control.casefold())
    held=list(q._held(state))+list(state['holds'].values())
    busy={'surface:wine-swg','input:swg-console'}|{lock for j in held for lock in j['locks']}
    need(not busy.intersection(locks))
    realm=state['realm']
    need(instance==state['instance']==realm['instance'] and digest(realm['generation'])
         and 'tatooine' in realm['scenes'] and q.realm.healthy(state))
    return dict(tickets=(1197,1163),tester=tester,locks=locks,generation=realm['generation'],
        instance=instance,server=realm['build'],client_source=CLIENT,server_source=SERVER,
        actors=1,scene='tatooine',kind='gui',ordinary=True,privileged=False,controls=())

def fresh_birth(host,lease,plan):
    """Consume the signed host's new-roster proof once, tied to this reservation."""
    reservation=host.reservation(lease)
    need(host.verify(lease,plan,'reserved',reservation) is True)
    need(reservation['tester']==plan['tester']=='W2' and reservation['recipe']=='wayfar1197'
        and reservation['generation']==plan['generation'] and reservation['instance']==plan['instance']
        and reservation['locks']==plan['locks'] and reservation['role']=='actor'
        and reservation['case']=='W1-1163' and digest(reservation['commitment'])
        and reservation['empty_before'] is True and reservation['exclusive'] is True)
    result=host.create_ordinary_once(lease)
    need(host.verify(lease,plan,'new-roster',result) is True)
    need(result['reservation']==reservation['commitment'] and result['ordinary'] is True
        and result['created']==result['selected'] and digest(result['created'])
        and result['roster']==(result['created'],) and digest(result['birth']))
    return result['birth']

class Observer:
    """Bind one host reservation, one new character and a single interactive process."""
    def __init__(self,plan,host):
        self.host=host
        self.plan=dict(plan)
        self.spent=False
    def observe(self):
        need(not self.spent)
        self.spent=True
        p=self.plan
        h=self.host
        # Admission and birth are authoritative one-use operations of the signed
        # supervisor, never inferred from availability or this local object.
        with h.admit_gui_once(dict(p)) as lease:
            need(h.verify(lease,p,'paired-install-and-separate-desktop') is True)
            seat,protected=h.desktop_inventory(lease)
            isolate(p,seat,protected)
            birth=fresh_birth(h,lease,p)
            with h.ordinary_foreground(lease,birth) as window:
                foreground(p,seat,protected,window.identity(),birth)
                pair=window.measure()
                need(pair['session']==window.identity()['session'] and pair['client']==seat['image'])
                need(h.verify(lease,p,'foreground',pair) is True and pair['birth']==birth
                    and pair['generation']==p['generation'] and pair['server']==p['server']
                    and pair['client_source']==CLIENT and pair['server_source']==SERVER)
                views=[]
                for phase in ('off','active','stopped'):
                    need(h.verify(lease,p,'foreground',pair) is True)
                    # Read existing evidence only. The separate event operator
                    # controls the cycle. Missing observations remain partial.
                    identity=window.identity()
                    need(foreground(p,seat,protected,identity,birth) and identity['session']==pair['session'])
                    row=window.settled_wayfar_view(phase)
                    if row is None:break
                    need(h.verify(lease,p,'view',pair,row) is True and row['phase']==phase)
                    views.append(dict(row))
                result=assess(pair,views) if len(views)==3 else ('unknown',)*3
                identity=window.identity()
                need(foreground(p,seat,protected,identity,birth) and identity['session']==pair['session'])
                return h.retain(lease,pair,views,result)
