"""Join separately verified plan rows into a matching user-supplied table."""
FACTIONS=('imperial','rebel')
def check(ok,why):
    if not ok:raise ValueError(why)
def row(b,k):
    matches=[line for line in b.splitlines()[2:] if line.split(b'\t',1)[0].lower()==k.encode()]
    check(len(matches)==1 and matches[0].split(b'\t')[0]==k.encode(),'missing or repeated '+k)
    return matches[0]
def append_rows(current,parent,child):
    keys=['item_eow_'+f+'_battle_plans' for f in FACTIONS]
    additions=[row(child,k)+b'\n' for k in keys]
    check(current.endswith(b'\n') and len(parent.splitlines())>=2 and current.splitlines()[:2]==child.splitlines()[:2]==parent.splitlines()[:2],'schema')
    check(b''.join(x for x in child.splitlines(True) if x not in additions)==parent,'unexpected donor change')
    for k in keys:
        check(not any(l.split(b'\t')[0].strip().lower()==k.encode() for l in current.splitlines()),'already present '+k)
    return current+b''.join(additions)
