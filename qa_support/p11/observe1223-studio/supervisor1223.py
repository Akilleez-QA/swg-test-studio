"""Offline only. Attach a single bounded observation source to the verified pair."""
from supervisor1222 import Exchange
from dispatch import GAME, PAIR, GUILD_ONLY, fingerprint, need, _hex, oid
from copy import deepcopy

REQUEST="454647b5afbacfe5e524860b6e4484d8fee7497d1513be8e759682ab205f45bb"

class Pair1223(Exchange):
    def __init__(self,job,host):
        need(job['request_sha']==REQUEST and job['deployment']['build']==GAME,'request')
        super().__init__(job,host)
        self.__host=host
        self.__bound=False
        self.__pins=None

    def poll(self):
        proof=super().poll()
        if proof is not None:
            self.__pins=fingerprint(proof)
        return proof

    def observe(self,proof):
        need(self.__pins and not self.__bound and self.__pins==fingerprint(proof),'paired receipts')
        self.__bound=True
        d=self.d
        a=self.a
        d.check()
        need(d.delivered and a['id']=='Controller-P11-292' and a['recipe']==PAIR and
             a['tester']=='W2' and d.pin==fingerprint(a) and
             tuple(a[k] for k in ('input_sha','auto766','player_source'))==GUILD_ONLY,'release')
        b={k:a[k] for k in ('attempt','generation','authorization_sha','id','recipe','tester')}
        pairs=[]
        for role in ('actor','partner'):
            lane=d.lanes[role]
            rec=proof[role]['setup']
            need(rec==lane['rows']['setup'] and _hex(rec['receipt_sha']) and
                 rec['row']['status']=='ready' and oid(lane['actor']),'proof')
            pairs.append(dict(role=role,actor=lane['actor'],nonce=lane['nonce'],
                request_sha=lane['request_sha'],receipt_sha=rec['receipt_sha'],
                creation_receipt_sha=lane['birth']['creation_receipt_sha']))
        b.update(owners=pairs,request=REQUEST,build=GAME)
        # Same signed foreground process, not a second request/permit.
        return self.__host.observer_port_once(d.pin,deepcopy(b))

def operate1223(ctx,attempt):
    # No deployed binding. A future measured release must supply its own route,
    # including the actual executable digest and this adapter's revision.
    import intake1222 as intake
    need(intake.RELEASE is not None and ctx[1]=='W2','inactive')
    host=intake.RELEASE.foreground(ctx,intake.CASE,attempt)
    host.require_bound_inputs()
    need(host.observation_binding('e1e9dd766e79c448a4150d751c652a1fb17f8b3a6c5bd14e28ab574e699deaea') is True,'unmeasured port')
    job=intake.begin(ctx,attempt)
    try:
        pair=Pair1223(job,host)
        task,tasks,a=pair.prepare(host.create_pair)
        return host.run_observed_pair(task,tasks,a,pair.poll,pair.observe)
    finally:
        host.retain_actual_disposition()
