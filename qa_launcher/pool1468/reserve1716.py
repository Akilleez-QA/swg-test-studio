"""Parent transaction adapter for the original joint Swift Heal evidence only."""
from copy import deepcopy
import re
from swg_test_studio.pull_board import transaction, audit, fingerprint as pin, require
from reservation1690 import current

_FIELDS = set('attempt build generation session allySession medic ally medicLife allyLife cast command phase sequence'.split())
_SCOPE = 'swift930932'
_COMMAND = re.compile(r'me_bacta_(ampule|grenade)_([1-6])')
_ERR = 'Swift Heal reservation held'


def _key(g):
    require(type(g) is dict and set(g)==_FIELDS and
            all(type(g[k]) is str and g[k].strip() for k in _FIELDS-{'sequence','medicLife','allyLife'})
            and all(type(g[k]) is int and 0<g[k]<2**53 for k in ('medicLife','allyLife'))
            and type(g['sequence']) is int and 0x40000000<g['sequence']<0x80000000
            and g['phase'] in ('initial','reuse') and g['session']!=g['allySession']
            and g['medic']!=g['ally'] and all(re.fullmatch('[1-9][0-9]{0,18}',g[k]) and
                1<int(g[k])<2**63 for k in ('medic','ally')), _ERR)
    m=_COMMAND.fullmatch(g['command'])
    require(m and not g['command'].endswith('grenade_6'),_ERR)
    return m[1]+'/'+g['phase']


def _change(state,j,g,receipt,admission):
    """Internal transaction body. No raw identities persisted in the ledger."""
    key=_key(g)
    j=current(state,j)
    require(j['status']=='running' and j['driver_active'] is True and 'report' not in j
            and j['attempt']==g['attempt'] and j['generation']==g['generation']==state['realm']['generation']
            and j['deadline']>state['now'] and j['spec']['actors']==2 and j['spec']['ordinary'] is True
            and sorted(j['spec']['tickets'])==['SWG-930','SWG-932']
            and admission.current(state,j,deepcopy(g)) is True, _ERR)
    scope=pin([j['id'],j['authorization_sha'],{k:g[k] for k in _FIELDS-{'command','phase','cast','sequence'}}])
    ledger=state.get(_SCOPE,{'scope':scope,'rows':[]})
    require(ledger['scope']==scope,_ERR)
    rows=ledger['rows']
    if receipt is None:
        require(len(rows)<4 and all('commit' in r and r['key']!=key and r['cast']!=pin(g['cast'])
                and r['sequence']!=pin(g['sequence']) for r in rows),_ERR)
        if g['phase']=='reuse':
            require(any(r['key']==key.split('/')[0]+'/initial' and
                        r['command']==pin(g['command']) for r in rows),_ERR)
        require(admission.verify_next(j,deepcopy(g),deepcopy(rows)) is True,_ERR)
        rows.append(dict(key=key,gate=pin(g),command=pin(g['command']),cast=pin(g['cast']),
                         sequence=pin(g['sequence']),at=state['now']))
        state[_SCOPE]=ledger
    else:
        require(rows and 'commit' not in rows[-1] and rows[-1]['gate']==pin(g)
                and receipt['state']=='settled' and receipt['issue'] is None and receipt['sent'] is True
                and receipt['attempted'] is True and receipt['applied'] is True and pin(receipt['gate'])==pin(g)
                and admission.verify_reply(j,deepcopy(g),deepcopy(receipt)) is True,_ERR)
        rows[-1]['commit']=pin(receipt)
    return dict(key=key,ordinal=len(rows),sha=pin(rows[-1]))


class Swift1716:
    """Use exclusively inside Studio's authenticated supervisor."""
    def __init__(self,ctx,case,admission):
        self.ctx,self.case,self.admission=ctx,case,admission

    def _run(self,gate,receipt):
        from fresh_queue import _current
        g=deepcopy(gate)
        _key(g)
        with transaction(*self.ctx) as (con,state):
            j=_current(self.ctx,state,self.case,g['attempt'])
            result=_change(state,j,g,deepcopy(receipt),self.admission)
            action='swift-reserve' if receipt is None else 'swift-applied'
            audit(con,self.ctx[1],action,self.case,result)
        return True

    def reserve(self,gate):
        return self._run(gate,None)

    def applied(self,gate,receipt):
        require(type(receipt) is dict,_ERR)
        return self._run(gate,receipt)
