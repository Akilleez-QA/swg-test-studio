"""One private, authenticated P13 craft projection. No transport or actions."""
from copy import deepcopy
import re

DRAFT = 0x4e690221
CHUM = 'object/tangible/fishing/bait/shared_bait_chum.iff'
PRODUCT = 'object/tangible/fishing/bait/shared_bait_synthetic.iff'
COUNTS = (5, 25, 15, 250) + (5,) * 10
PHASES = ('original', 'loaded', 'returned', 'reloaded', 'crafted')


def oid(x):
    return isinstance(x, str) and re.fullmatch('[1-9][0-9]{0,18}', x) and int(x) < 2**63


def integer(x):
    return type(x) is int and 0 <= x <= 2147483647


def read(grant, ledger, verify):
    """verify(grant,ledger) must authenticate all originals and their ordered linkage.
    rows covers all Chum and Synthetic Bait in the actor/tool/schematic custody
    tree, including containers. Missing rows on a partial index prove nothing.
    A returned result contains private IDs. Only export bounded observations.
    """
    out = dict(original=None, returned=None, reloaded=None, consumed=None,
               refund=None, product=None, uses=None, baseXP=None, issue=None)
    field = 'authentication'

    def need(ok, name, expected=True, actual=None):
        if not ok:
            out['issue'] = dict(field=name, expected=expected, actual=actual)
            raise ValueError

    try:
        g, t = deepcopy(grant), deepcopy(ledger)
        need(verify(deepcopy(g), deepcopy(t)) is True, field)
        field = 'binding'
        need(all(type(g[k]) is str and g[k] for k in ('attempt','session','generation','build')), field)
        need(type(g['opened_ms']) is int and type(g['expires_ms']) is int and
             0 <= g['opened_ms'] < g['expires_ms'], field)
        roots = [g[k] for k in ('actor','bag','schematic')]
        need(all(map(oid,roots)) and len(set(roots)) == 3 and t['binding'] == g and
             type(g['draft']) is int and g['draft'] == DRAFT, field)
        field = 'supply'
        s = t['supply']
        need(s['actor'] == g['actor'] and s['bag'] == g['bag'], field)
        items = s['items']
        need(type(items) is list and len(items) == 14, 'supply.length')
        ids = set(roots)
        for slot, item in enumerate(items):
            field = 'supply.' + str(slot)
            need(integer(item['slot']) and item['slot'] == slot and oid(item['id']) and
                 item['id'] not in ids and (item['type'] is None if slot == 3 else oid(item['type'])), field)
            ids.add(item['id'])
            n = item.get('count')
            need(integer(n) and n == COUNTS[slot], field+'.count', COUNTS[slot], n if integer(n) else None)
        chum = items[3]['id']
        out['original'] = items[3]['count']
        frames = t['frames']
        need(type(frames) is list and len(frames) <= len(PHASES), 'frames')
        previous, at = -1, g['opened_ms']
        for i, phase in enumerate(PHASES):
            field = phase
            need(i < len(frames), phase+'.missing')
            f = frames[i]
            need(f['phase'] == phase and f['binding'] == g and type(f['sequence']) is int
                 and f['sequence'] > previous, phase+'.order')
            need(type(f['observed_ms']) is int and at <= f['observed_ms'] < g['expires_ms'], phase+'.observed_ms')
            previous, at = f['sequence'], f['observed_ms']
            need(f.get('complete') is True and type(f.get('rows')) is list, phase+'.coverage')
            rows = f['rows']
            need(all(oid(x['id']) and oid(x['parent']) and x['template'] in (CHUM,PRODUCT)
                     and integer(x['count']) for x in rows) and
                 len({x['id'] for x in rows}) == len(rows), phase+'.rows')
            if phase == 'crafted':
                break
            loaded = phase in ('loaded','reloaded')
            need(f.get('preassembly') is True, phase+'.preassembly')
            need(len(rows) == 1 and rows[0]['template'] == CHUM and rows[0]['id'] == chum,
                 phase+'.identity')
            row = rows[0]
            need(row['parent'] == g['schematic' if loaded else 'bag'], phase+'.parent')
            need(row['count'] == 250, phase+'.count', 250, row['count'])
            need(f.get('slot3') == ([chum] if loaded else []), phase+'.slot3')
            if phase in ('returned','reloaded'):
                out[phase] = row['count']

        field = 'crafted.completion'
        need(f.get('success') is True and f.get('realPrototype') is True and
             f.get('settled') is True, field)
        out['refund'] = sum(x['count'] for x in rows if x['template'] == CHUM)
        products = [x for x in rows if x['template'] == PRODUCT]
        need(len(products) == 1 and oid(f['product']) and products[0]['id'] == f['product']
             and f['product'] not in ids and products[0]['parent'] == g['bag'], 'crafted.product')
        out.update(product=f['product'], uses=products[0]['count'])
        xp = f.get('xp')
        if (type(xp) is dict and xp.get('product') == out['product'] and
                xp.get('field') == 'crafting.creator.xp' and integer(xp.get('value'))):
            out['baseXP'] = xp['value']
        need(not any(x['template'] == CHUM for x in rows), 'crafted.refund', 0, out['refund'])
        field = 'crafted.consumption'
        # Actual per-slot debits tied to original source objects, never copied
        # from the recipe, loaded preview or absence from client visibility.
        debits = f.get('debits')
        need(type(debits) is list and len(debits) == len(items), field)
        for j, (a,b) in enumerate(zip(items,debits)):
            need(integer(b['slot']) and a['slot'] == b['slot'] and a['id'] == b['id']
                 and a['type'] == b['type'], field+'.identity')
            n = b.get('count')
            need(integer(n) and n == a['count'], field+'.'+str(j), a['count'], n if integer(n) else None)
        out['consumed'] = debits[3]['count']
        need(out['uses'] == 5, 'crafted.uses', 5, out['uses'])
        need(out['baseXP'] == 160, 'crafted.baseXP', 160, out['baseXP'])
    except Exception:
        if out['issue'] is None:
            out['issue'] = dict(field=field, expected='authenticated observation', actual=None)
    return out
