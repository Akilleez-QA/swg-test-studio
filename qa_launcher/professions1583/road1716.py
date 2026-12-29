"""Offline SWG-930/932 primary-road source. Neither admission nor a scheduler."""
from hashlib import sha256
from pathlib import Path
import json
import re
if __package__:
    from . import medic1711, road1605
else:
    import medic1711, road1605

RECIPE = 'swift930'
BASE = 'fc9acb4cf8eb0187474c73ce81d12c384db24412755d5e102e78500abd3e5c65'

def require(ok, reason):
    if not ok:
        raise ValueError('road1716-' + reason)

def specialize(shared, compiled, progression, starter, characters, player, master_dir, series,
               *, tester, recipe, profile):
    """Only trusted Studio composition inputs. No runtime profile or caller-supplied seal."""
    require(type(tester) is str and re.fullmatch(r'W[1-9][0-9]?',tester)
            and type(recipe) is str and recipe==RECIPE, 'scope')
    actual = medic1711.resolve(shared,compiled,progression,starter,characters,player,master_dir,series)
    require(actual==profile,'profile')
    plan=actual['plan']
    entry=plan['entry']
    require(plan['setup']['starter1591']==['medic_1a','science_medic','class_medic_phase1_novice']
            and entry['strClassName']=='medic' and entry['templateName']=='medic_1a'
            and entry['expertiseTrees']==[16,17,30] and plan['training']
            and plan['requested']['expertise']['abilities']==['me_bacta_grenade_1'],'specialty')
    args,fields=road1605._resolve(road1605._inputs(shared,compiled),plan['requested'])
    key,path,pool,low,high=args
    require(args==plan['road'] and (key,pool,low,high)==('medic_1a','combat_general',85,90)
            and path==entry['skills'] and fields[5::3]==path and fields[6::3]==actual['costs']
            and fields[4]==actual['starts'][low] and all(re.fullmatch('[a-z0-9_]+',s) for s in path),'road')
    raw=Path(road1605.__file__).with_name('road1591.in').read_bytes()
    require(sha256(raw).hexdigest()==BASE==road1605.FRAGMENT,'fragment')
    text=raw.decode()
    def once(old,new):
        nonlocal text
        require(text.count(old)==1,'anchor')
        text=text.replace(old,new)
    # Original plan serialization includes the tester and recipe from a766Bound.
    digest=sha256('|'.join(map(str,[tester,recipe,*fields])).encode('ascii')).hexdigest()
    once('@PIN@',digest)
    once('boolean p1591Road(', 'boolean swift1716Road(')
    once('"m915-settle"', '"swift930-settle"')
    # Keep the common once marker. Another road must not spend this same run.
    once('        String seal=jedi501Seal', '''        jedi501Require("'''+tester+'''".equals(p[1]) && "swift930".equals(p[2]),"swift930-scope");
        jedi501Require("medic_1a".equals(template) && p1583Key("medic").equals(p1583Class(template))
            && '''+json.dumps(player)+'''.equals(getTemplateName(s)) && hasSkill(s,"class_medic_phase1_novice"),
            "swift930-specialty");
        String seal=jedi501Seal''')
    once('        if(cl>=level){','''        String before=p1583Road(s,template,template,path,pool,true);
        jedi501Require(!"null".equals(before) && ("{"+p1583Key(template)+":"+before+"}").equals(
            r.get("p1583.progression.before")),"swift930-before");
        if(cl>=level){''')
    # No alternative path or amount arguments at the call site.
    literal = ','.join(map(json.dumps,path))
    text += '''
    private static boolean swift1716Primary(obj_id s,java.util.Map<String,String> r) throws Exception {
        return swift1716Road(s,r,"medic_1a",new String[]{'''+literal+'''},"combat_general",85,90);
    }
'''
    return text
