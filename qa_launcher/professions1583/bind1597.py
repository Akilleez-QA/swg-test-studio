"""For the trusted signed requirements compiler and its current private owner only."""
from pathlib import Path
import hashlib
import json

def players1597():
    raw=Path(__file__).with_name('characters.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!='ad40a77db31f2ccc497a4add89eb5a920f994b0fad36a19e915d7d2b9c24e47e':
        raise ValueError('character-source')
    return json.loads(raw)['players']

def character_binding(ticket,plan,starter,read_features):
    def check(ok,key):
        if not ok: raise ValueError('character-'+key)
    template=plan['setup'].get('playerTemplate1597')
    players=players1597()
    check(type(template) is str and template in players,'unlisted')
    row=players[template]
    required=row['requiredGameFeatures']
    check(row['template']==template and type(required) is int and required in (0,16),'source')
    observed=None
    if required:
        check(callable(read_features),'feature-unknown')
        bits=read_features(ticket['attempt'],ticket['slot'],ticket['generation'],ticket['authorization_sha'])
        check(type(bits) is int and 0<=bits<=0xffffffff,'feature-unknown')
        observed=bits & required
        check(observed==required,'feature-missing')
    return dict(template=template,features=observed,starter=starter)
