"""Project existing authenticated originals only. No observation or dispatch."""
import json
from copy import deepcopy
if __package__:
    from .inventory1632 import DRAFT, PHASES, PRODUCT, oid, integer, read
else:
    from inventory1632 import DRAFT, PHASES, PRODUCT, oid, integer, read

def unique(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError('duplicate')
    return d

def project(record, authenticate):
    field = 'authentication'
    frames = []
    try:
        data = deepcopy(authenticate(record))
        job = data['job']
        field = 'job'
        if (job['tester'], job['recipe'],job['draft']) != ('W5','bait607',DRAFT):
            raise ValueError
        names = ('actor','bag','tool','schematic')
        if not all(oid(job[k]) for k in names) or len({job[k] for k in names}) != 4:
            raise ValueError
        ledger = dict(binding=job, supply=data['supply'], frames=frames)
        field = 'observations'
        observations = data['observations']
        if type(observations) is not list or len(observations)>len(PHASES):
            raise ValueError
        preview = None
        for phase, pair in zip(PHASES, observations):
            field = phase+'.binding'
            if pair['binding']!=job:
                raise ValueError
            field = phase+'.raw'
            raw = pair['custody']
            if type(raw) is not str or not raw.isascii() or len(raw)>4096:
                raise ValueError
            r = json.loads(raw, object_pairs_hook=unique)
            if any(r[k]!=job[k] for k in names) or r['phase']!=phase or r['complete'] is not True:
                raise ValueError
            f = dict(binding=job,phase=phase,sequence=pair['sequence'],observed_ms=r['observed_ms'],
                     complete=r['complete'],rows=r['rows'])
            if phase != 'crafted':
                field = phase+'.preview'
                if preview is None:
                    preview = r['preview']
                if (not oid(preview) or preview in {job[k] for k in names} or
                    preview in {x['id'] for x in data['supply']['items']} or preview!=r['preview']):
                    raise ValueError
                matches = [x for x in f['rows'] if x['id']==preview]
                if (len(matches)!=1 or matches[0]['parent']!=job['tool'] or
                    matches[0]['template']!=PRODUCT or not integer(matches[0]['count'])):
                    raise ValueError
                # Only this exact temporary tool slot is a preview. Nothing
                # nested in it, or elsewhere in the tree, is discarded.
                f['rows']=[x for x in f['rows'] if x['id']!=preview]
                field = phase+'.craftingStage'
                if type(pair.get('craftingStage')) is not int or pair['craftingStage']!=2:
                    raise ValueError
                f.update(preassembly=True,slot3=r['slot3'])
            else:
                field = phase+'.kept'
                if (r['preview'] is not None or r['slot3'] is not None or
                    pair['product']!=preview or pair['realPrototype'] is not True or
                    pair['success'] is not True or pair['settled'] is not True):
                    raise ValueError
                for k in ('product','realPrototype','success','settled','debits','xp'):
                    f[k]=pair.get(k)
            frames.append(f)
        field=None
    except Exception:
        if not frames:
            return dict(issue=dict(field=field,expected='matched original',actual=None))
    # Already authenticated above. Restrict the A1632 callback to that exact
    # derived input, with no public "verified" flag or caller-supplied frame.
    result=read(job,ledger,lambda g,t:g==job and t==ledger)
    if field and result['issue'] and result['issue']['field'].endswith('.missing'):
        result['issue']=dict(field=field,expected='matched original',actual=None)
    return result
