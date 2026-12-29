"""Verify the legacy import without changing it or clearing its locks."""
def archived(k,source):
    if k!='W1-1163' or source.get('path')!='assignments/W1-1163.md':
        raise ValueError('different legacy reference')
    return dict(id=k,case='1163',requester='W6',source=source,legacy='historical',status='archived',
                reason='Imported historical — review evidence and remaining scope',priority=1,version=1,history=[])

def check(state,k,source,pin,expected):
    original=state['jobs'][k]
    digest=pin(original)
    if not (digest==expected==pin(archived(k,source)) and k not in state['holds']
            and k not in state.get('fresh825',{}) and
            not any(key!=k and row.get('case')=='1163' and row.get('status') not in ('archived','acknowledged','collected')
                for key,row in state['jobs'].items())):
        raise ValueError('retain legacy case and reservations')
    return digest
