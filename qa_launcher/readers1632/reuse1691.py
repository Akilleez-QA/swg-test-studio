"""Generate a private theater copy of the existing validators only."""
from hashlib import sha256
def reuse1691(walk,transport):
    if sha256(walk).hexdigest()!='5704f2d8e863cea8ebc726ca1f5cd15981fd41744eecb2e0b4c1144e4b0dc402' or sha256(transport).hexdigest()!='26bbc3e126470cd073c4726746c73268715c6b975c8017f44d0e91f4a4ef1e83':
        raise ValueError('1691-source')
    w=walk.decode().replace("import {need,ports} from './festival_transit.mjs'",
        "import {need} from './festival_transit.mjs'\nconst ports={theater:['tatooine','theater',3290.75,-4759.32]}")
    t=transport.decode()
    m=t[t.index('function matches('):t.index('// An Examine-only')]
    return (w+"\nconst file='conversation/storyteller_vendor'\nexport "+m).encode()
