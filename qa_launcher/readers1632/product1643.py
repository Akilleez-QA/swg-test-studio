"""Private projection of the original Structure Trader kept-product receipts.
Studio verifies complete custody, effective lookup winners and original scope.
No transport, commands, generated data, grants or rendering.
"""
from copy import deepcopy
from math import isfinite
import re

# A1310 expectations only. Draft CRC selects a row, never supplies actual values.
RECIPES = {
    0x2c4242d3: (929, 0x0786d543, 'shared_tapestry_pole.iff', 'appearance/frn_tapestry_pole.apt', 5000),
    0xe3db9306: (950, 0x8ab35f53, 'shared_frn_all_light_chair_s01_hue.iff', 'appearance/frn_jedi_chair_light_s1_hue.apt', 200),
    0x38cc3b91: (951, 0x9873bc4e, 'shared_frn_all_light_chair_s02_hue.iff', 'appearance/frn_jedi_chair_light_s2_hue.apt', 200),
    0x2cf43418: (952, 0x836fddf5, 'shared_frn_all_dark_chair_s01_hue.iff', 'appearance/frn_jedi_dark_chair_s01_hue.apt', 200),
    0xf7e39c8f: (953, 0x91af3ee8, 'shared_frn_all_dark_chair_s02_hue.iff', 'appearance/frn_jedi_dark_chair_s02_hue.apt', 200),
    0x2178127d: (954, 0x2e61a81e, 'shared_frn_all_dark_throne_hue.iff', 'appearance/frn_jedi_throne_dark_hue.apt', 200),
    0xdc875e95: (955, 0x7b85a2f3, 'shared_frn_all_light_throne_hue.iff', 'appearance/frn_jedi_throne_light_hue.apt', 200),
    0x13fbeabd: (956, 0xea69faff, 'shared_frn_all_table_dark_02_hue.iff', 'appearance/frn_jedi_dark_table_s02_hue.apt', 375),
    0xc8ec422a: (957, 0xf8a919e2, 'shared_frn_all_table_dark_01_hue.iff', 'appearance/frn_jedi_dark_table_hue.apt', 375),
    0x0078e62b: (958, 0xa92a6fd3, 'shared_frn_all_table_light_02_hue.iff', 'appearance/frn_jedi_light_table_s02_hue.apt', 375),
    0xdb6f4ebc: (959, 0xbbea8cce, 'shared_frn_all_table_light_01_hue.iff', 'appearance/frn_jedi_light_table_s01_hue.apt', 375),
}


def oid(value):
    return type(value) is str and re.fullmatch('[1-9][0-9]{0,18}',value) and int(value)<2**63


def read(record, authenticate):
    """One authenticated batch, original ordering. Private output, no verdict."""
    data = deepcopy(authenticate(record))
    out = dict(products=[], missingRows=sorted(x[0] for x in RECIPES.values()), issue=None)
    seen = set()
    def note(field, expected, actual, result=None):
        problem = dict(field=field,expected=expected,actual=actual)
        if result is not None:
            result['issues'].append(problem)
        if out['issue'] is None:
            out['issue'] = problem

    field = 'authentication'
    try:
        scope = data['scope']
        field = 'scope'
        if (not oid(scope['actor']) or not oid(scope['bag']) or scope['actor']==scope['bag']
                or scope['tester']!='W5' or scope['recipe']!='structures822' or
                not re.fullmatch('[a-f0-9]{64}',scope['request_sha']) or
                not all(type(scope[k]) is str and scope[k] for k in ('attempt','generation','build','session'))
                or type(scope['opened_ms']) is not int or type(scope['expires_ms']) is not int
                or not 0<scope['opened_ms']<scope['expires_ms']):
            raise ValueError
        field = 'observations'
        pairs = data['observations']
        if type(pairs) is not list or len(pairs)>len(RECIPES):
            raise ValueError
        last, at = -1, scope['opened_ms']
        reserved = {scope['actor'],scope['bag']}
        tools = set()
        for pair in pairs:
            field = 'binding'
            job, original, final = pair['job'], pair['original'], pair['crafted']
            draft = job['draft']
            if (type(draft) is not int or draft not in RECIPES or draft in seen or
                    any(job[k]!=v for k,v in scope.items())):
                raise ValueError
            row, crc, name, appearance, base = RECIPES[draft]
            for phase, f in [('original',original),('crafted',final)]:
                field = phase+'.binding'
                if (f['binding']!=job or f['phase']!=phase or f['complete'] is not True or
                        type(f['sequence']) is not int or f['sequence']<=last or
                        type(f['observed_ms']) is not int or not at<=f['observed_ms']<scope['expires_ms']):
                    raise ValueError
                last,at=f['sequence'],f['observed_ms']
            field = 'kept'
            product, tool, ms = original['preview'],job['tool'],job['schematic']
            if (not all(oid(k) for k in (product,tool,ms)) or len({product,tool,ms})!=3 or
                    reserved.intersection((product,tool,ms)) or tools.intersection((product,ms)) or
                    final['product']!=product or any(final[k] is not True for k in ('realPrototype','success','settled'))):
                raise ValueError
            field = 'custody'
            for f,parent in ((original,tool),(final,scope['bag'])):
                matches=[x for x in f['rows'] if x['id']==product]
                if len(matches)!=1 or matches[0]['parent']!=parent:
                    raise ValueError
            item=matches[0]
            seen.add(draft)
            reserved.update((ms,product))
            tools.add(tool)
            out['missingRows'].remove(row)
            result=dict(row=row,draft=draft,product=product,issues=[],facts={},rendered=None)
            out['products'].append(result)

            def fact(key, value, expected, ok=None):
                result['facts'][key]=value
                if ok is None:
                    ok=type(value) is type(expected) and value==expected
                if not ok:
                    note(str(row)+'.'+key,expected,value,result)

            root='object/tangible/furniture/'+('decorative/' if row==929 else 'jedi/')
            field='resolved'
            fact('server',item.get('template'),root+name.removeprefix('shared_'))
            resolved=final.get('resolved')
            if not isinstance(resolved,dict) or resolved.get('product')!=product or type(resolved.get('life')) is not int or resolved['life']<=0:
                resolved={}
                note(str(row)+'.resolution','same delivered object',None,result)
            fact('sharedCRC',resolved.get('crc'),crc)
            fact('shared',resolved.get('template'),root+name)
            fact('appearance',resolved.get('appearance'),appearance)
            fact('maxHitpoints',item.get('maxHitpoints'),1000)
            quality=item.get('item_quality')
            if not isinstance(quality,dict):
                quality={}
            present=quality.get('present')
            value=quality.get('value')
            fact('qualityPresent',present,row!=929)
            if present is True:
                fact('quality',value,'1..100',type(value) in (int,float) and 1<=value<=100 and isfinite(value))
            elif value is not None:
                fact('quality',value,None)
            field='xp'
            xp=final.get('xp')
            if not isinstance(xp,dict) or xp.get('product')!=product or xp.get('field')!='crafting.creator.xp':
                note(str(row)+'.xp','same-product crafting.creator.xp',None,result)
                xp={}
            fact('baseXP',xp.get('value'),base)
            # Optional independent evidence. An appearance path proves no pixels.
            rendered=final.get('rendered')
            if rendered is not None:
                field='rendered'
                if (rendered.get('product')==product and type(resolved.get('life')) is int and
                        resolved['life']>0 and type(rendered.get('life')) is int and
                        rendered['life']==resolved['life'] and type(rendered.get('evidence')) is str and
                        re.fullmatch('[a-f0-9]{64}',rendered['evidence']) and int(rendered['evidence'],16)):
                    result['rendered']=rendered['evidence']
                else:
                    note(str(row)+'.rendered','same final lifetime and evidence',None,result)
        if out['missingRows']:
            note('coverage','one kept product per original row',out['missingRows'][:])
    except (KeyError,TypeError,ValueError,AttributeError):
        note(field,'authenticated original observation',None)
    return out
