"""Offline integration points. Requires the trusted release host and signed exchange."""

def extend(source):
    def replace(a,b):
        nonlocal source
        if source.count(a)!=1:raise ValueError('host changed')
        source=source.replace(a,b)
    replace('  let busy=false', '  let removal\n  let busy=false')
    replace('    if(stopped||issue||finished)return',"""    if(finished&&removal&&!stopped&&!issue)return removal.receive(e,peer,epoch)
    if(stopped||issue||finished)return""")
    replace('    finished=true',"""    if(!shop)removal=watchRemoval(origin,index,actor,receipt.target,epoch)
    finished=true""")
    replace('    boarding:()=>','    removalStatus:()=>removal?.status()??"unknown",\n    boarding:()=>')
    return "import {watchRemoval} from './retirement.mjs'\n"+source

class Close:
    """Never send twice after an uncertain write. Supervisor owns durable exclusion."""
    def __init__(self,wire,setup):
        self.wire=wire
        self.setup=setup
        self.spent=False

    def finish(self,host,matched):
        if self.spent or type(matched) is not bool:raise ValueError('retain fixture')
        self.spent=True
        sent=self.wire.terminal1391_end(self.setup,'done' if matched else 'abort')
        # Must recheck grant, protected directory identity, permit and exact setup bytes
        # under the reserved site lock before an exclusive no-replace publication.
        if host.publish_terminal_once(self.setup,sent) is not True:raise ValueError('uncertain delivery')
        result,at=host.authenticated_result(self.setup)
        outcome=self.wire.terminal1391_cleanup(self.setup,sent,result,at)
        if outcome!='done' or not matched:return 'partial'
        return 'correlated' if host.removal_status(self.setup)=='removed' else 'retain'
