"""Apply only to the inactive P13 host. Release authority remains independent."""
from pathlib import Path
import json,re

def adapt(base):
    files=('birth1198.mjs','fresh_create.py','fresh_operator.py')
    old={k:(base/k).read_text() for k in files}
    out=old.copy()
    def edit(k,a,b):
        if out[k].count(a)!=1: raise ValueError('incompatible P13 host')
        out[k]=out[k].replace(a,b)
    source=(base/'fresh_create.mjs').read_text().split('const refusals=new Map([',1)[1].split('])',1)[0]
    mapping=dict(re.findall(r"\['(name_declined_[a-z_]+)','([a-z-]+)'\]",source))
    if len(mapping)!=15:raise ValueError('unknown vocabulary')
    mapping.update(name_declined_number='name-number',name_declined_developer='name-developer',
                   name_declined_fictionally_reserved='name-fiction-reserved')
    keys=[['ui',k,v] for k,v in mapping.items()]+[['shared','character_create_failed_bad_location','starting-location']]
    if sorted(keys)!=sorted(json.loads(Path(__file__).with_name('labels.json').read_text())):
        raise ValueError('public vocabulary changed')
    edit(files[0],'const validId =',"""const named367 = """+json.dumps(keys,indent=2)+""".map(
  ([table,key,label])=>[Buffer.concat([text(table),le(0),text(key)]),label])
const validId =""")
    edit(files[0],"value.equals(species)?'species-permission':'creation-refused-other'", """ticket.id==='Controller-P13-367'?
          (named367.find(([canonical])=>value.equals(canonical))?.[1]??'creation-refused-other'):
          value.equals(species)?'species-permission':'creation-refused-other'""")
    edit(files[1],'def _imperial(t):','''def p13_refusal(case,recipe,tester,value):
    if type(value) is not str:return False
    if (case,recipe,tester)==("Controller-P13-367","entertainer367","W3"):
        return value in _REFUSALS or value in ("name-number","name-developer","name-fiction-reserved")
    return (case,recipe,tester)==("Controller-P13-219","chronicles219","W8") and value in (
        "species-permission","creation-refused-other")


def _imperial(t):''')
    edit(files[1],'response["refusal"] in ("species-permission","creation-refused-other")',
         'p13_refusal(ticket["id"],ticket["recipe"],ticket["tester"],response["refusal"])')
    edit(files[2],'''if j["recipe"] in ("entertainer367","chronicles219") and birth.get("refusal") in (
                    "species-permission","creation-refused-other"):''','''if birth["status"]=="rejected" and birth["reason"]=="creation-refused" and fresh_create.p13_refusal(
                    j["id"],j["recipe"],j["tester"],birth.get("refusal")):''')
    return out
