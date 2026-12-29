"""Validate trusted desktop inventory and actual foreground bindings offline."""
from paired import need,digest,CLIENT

def isolate(plan, seat, protected):
    need(plan['tester']=='W2' and plan['kind']=='gui' and plan['actors']==1
        and plan['ordinary'] is True and plan['privileged'] is False and not plan['controls'])
    need(plan['locks']==('surface:'+seat['surface'].casefold(),'input:'+seat['input'].casefold()))
    need(set(plan['locks']).isdisjoint({'surface:wine-swg','input:swg-console'}))
    need(seat['owner']==plan['tester'] and seat['registered'] is True
        and seat['client_source']==CLIENT and digest(seat['image']) and seat['exclusive'] is True)
    # These are measured resource identities, not user-chosen display names.
    fields=('desktop_id','input_channel_id','prefix_id','installation_id','recovery_root_id')
    need(protected and all(digest(seat[k]) for k in fields))
    for other in protected:
        need(all(digest(other[k]) and other[k]!=seat[k] for k in fields))
    return tuple(seat[k] for k in fields)

def foreground(plan,seat,protected,view,birth):
    resources=isolate(plan,seat,protected)
    need(view['resources']==resources and view['focused'] is True and view['unlocked'] is True
        and view['owner']==plan['tester'] and view['locks']==plan['locks']
        and view['generation']==plan['generation'] and view['instance']==plan['instance']
        and view['server']==plan['server'] and view['running_client']==seat['image']
        and view['birth']==birth and digest(birth) and digest(view['session']))
    return True
