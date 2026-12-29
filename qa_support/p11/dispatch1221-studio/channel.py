"""Scoped handler for the authenticated C766 directory-lock helper.
No process spawn, directory selection, alternate channel, mutation of evidence or retry.
Caller provides existing exclusive publish, identity and stable read primitives.
"""
from hashlib import sha256

def channel1221(op,actor,stamp,permit,proof,phase,identity,names,read,publish):
    def check(ok):
        if not ok: raise ValueError('channel')
    p=permit.split('|')
    check(len(p)==12 and p[0]=='A766' and p[3]==actor and p[1:3] in
          (['W2','guild292'],['W7','gcw247pad248']) and len(proof.split('|'))==13 and
          proof.split('|')[:11]==p[:11] and sha256(proof.encode('ascii')).hexdigest()==p[11])
    stages=('setup',) if p[1]=='W2' else ('setup','declared','landing')
    check(identity()==stamp and phase in stages)
    fixed={'creation.proof':proof,'request.permit':permit}
    if op=='begin':
        check(phase=='setup' and not names())
        for name in ('creation.proof','request.permit'):
            publish(name,fixed[name])
        check(set(names())==set(fixed) and all(read(k)==v for k,v in fixed.items()) and identity()==stamp)
        return True
    check(op=='poll')
    present=set(names())
    possibilities=[set(fixed),set(fixed)|{'setup.used'}]
    for key in stages: possibilities.append(possibilities[-1]|{key+'.json'})
    check(present in possibilities and all(read(k)==v for k,v in fixed.items()))
    if 'setup.used' in present:check(read('setup.used')==permit)
    if phase=='setup':check('declared.json' not in present)
    if phase+'.json' not in present:
        check(set(names())==present and identity()==stamp)
        return None
    result={k:read(k) for k in present}
    check(all(isinstance(v,str) and v.isascii() and 0<len(v)<=4096 and v==read(k)
              for k,v in result.items()) and set(names())==present and identity()==stamp)
    return result
