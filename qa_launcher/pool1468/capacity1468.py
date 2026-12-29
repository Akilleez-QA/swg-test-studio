"""Manager-only signed board projection. No sweeps or workflow lookup for testers."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))


def capacity(root,state):
    import fresh_queue as q
    from swg_test_studio import pull
    from swg_test_studio.authority import effective
    roles=effective(state)
    selected={role for row in state['owner_recovery1233'] for role in row['roles']}
    busy={j['tester'] for j in q._held(state,testers=True)}
    charged,locks=q._resources(state)
    free=[i for i in q.SLOTS if i not in state['setup']['slots'] and i not in locks and 'slot:'+i not in locks]
    result={}
    for i in range(2,12):
        role='W'+str(i)
        member=state['members'].get(role)
        if member and member['capabilities']:
            pull.member_ok(root,state,role)
        result[role]=dict(membership='absent' if not member else 'requester' if not member['capabilities']
              else 'protocol' if 'protocol' in member['capabilities'] else 'other',
              managed=role in selected and role in roles or role in state.get('pool1468',{}),
              occupied=role in busy)
    return dict(roles=result,charged=charged,unreserved=min(len(free),max(0,10-charged)),
                legacy_driver='driver:local-node' in locks)
