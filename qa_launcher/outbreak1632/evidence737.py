"""Private reducer. Studio authenticates the grant, original trace and ordinary
defeat independently. No commands, draws, item operations or admission."""
from hashlib import sha256
import re

BASE = '7f18852079a6e3ecfb8cdd056dd29ef536d11af6af0033448f757a75e8d41e0c'
ORDER = 'a7c79ec398b15f681c66b24e899f201697b585ed18135458841c5d4c1a23acd0'
MOB = 'outbreak_afflicted_maintenance_boss'
TABLE = 'npc/undead_boss_81_90:cornburr'
POOL = 'specific_npc/undead:undead_boss_cornburr'
TARGET = 'item_outbreak_cornburr_brain'


def reduce737(bound, trace, defeat):
    """After host verification only. All Trace737 values are Java strings."""
    row = trace if type(trace) is dict else {}
    result = dict(matches=None, phase=row.get('phase'), elapsedMs=row.get('elapsedMs'),
                  firstStop=row.get('firstStop'), roll=row.get('itemRoll'),
                  choice=row.get('choice'), item=row.get('item'), staticItem=row.get('staticItem'))
    def check(ok, field, expected, actual):
        if not ok:
            result.update(field=field,expected=expected,actual=actual)
            raise ValueError
    def eq(field, expected):
        check(row.get(field)==expected,field,expected,row.get(field))
    def num(field, lo, hi):
        v=row.get(field)
        check(type(v) is str and re.fullmatch(r'0|[1-9][0-9]{0,18}',v)
              and lo<=int(v)<=hi,field,[lo,hi],v)
        return int(v)
    try:
        check(type(bound) is dict and bound.get('recipe')=='outbreak737','recipe','outbreak737',None)
        check(bound.get('referenceClass')==BASE,'referenceClass',BASE,bound.get('referenceClass'))
        for k,n in [('nonce',32),('attempt',32),('generation',64),('request_sha',64)]:
            x=bound.get(k)
            check(type(x) is str and re.fullmatch('[a-f0-9]{%d}'%n,x) and int(x,16)>0,k,'bound digest',x)
        check(bound['nonce']!=bound['attempt'],'nonce','distinct','alias')
        eq('request_sha',bound['request_sha'])
        eq('host_generation',bound['generation'])
        eq('host_nonce',bound['nonce'])
        eq('actor',bound.get('actor'))
        actor=num('actor',2,2**63-1)
        check(not row.get('firstStop'),'firstStop',None,row.get('firstStop'))
        eq('expectedMob',MOB)
        npc=num('npc',2,2**63-1)
        for k in ('host_created737','host_npc','host_eligible1632'):
            eq(k,str(npc))
        eq('host_level1632','95')
        eq('gateTable',TABLE)
        eq('gatePct','100')
        num('gate',1,99)
        check(type(defeat) is dict,'defeat','authenticated ordinary defeat',None)
        for k in ('actor','attempt','generation','nonce','request_sha'):
            check(defeat.get(k)==bound[k],'defeat.'+k,bound[k],defeat.get(k))
        check(defeat.get('npc')==str(npc),'defeat.npc',str(npc),defeat.get('npc'))
        for k in ('ordinary','solo','defeated'):
            check(defeat.get(k) is True,'defeat.'+k,True,defeat.get(k))
        eq('creditedCount','1')
        eq('ownerMatched','true')
        eq('mob',MOB)
        eq('table',TABLE)
        eq('numItems','1')
        bag=num('bag',2,2**63-1)
        eq('host_bag1632',str(bag))
        before=num('before',0,64)
        eq('typeRoll','0')
        eq('typeMax','0')
        eq('pool',POOL)
        eq('rows','13')
        column=[row.get('row'+str(i)) for i in range(13)]
        for i,key in enumerate(column):
            check(type(key) is str and re.fullmatch('[a-z0-9_]{1,192}',key),'row'+str(i),'static key',key)
        digest=sha256('|'.join(column).encode('ascii')).hexdigest()
        check(digest==ORDER,'effectiveOrder',ORDER,digest)
        eq('target',TARGET)
        eq('targetIndex','0')
        eq('itemMax','1199')
        eq('cut','120')
        roll=num('itemRoll',0,1199)
        expected=column[0 if roll<120 else 1+roll%12]
        result['expectedKey']=expected
        eq('phase','finished')
        num('elapsedMs',0,299999)
        eq('added','1')
        eq('after',str(before+1))
        item=num('item',2,2**63-1)
        check(len({actor,npc,bag,item})==4,'identity','four distinct IDs','alias')
        eq('parent',str(bag))
        for k in ('choice','staticItem'):
            check(row.get(k) in column,k,'known column value',row.get(k))
        result['matches']=row['choice']==row['staticItem']==expected
        eq('choice',expected)
        eq('staticItem',expected)
    except ValueError:
        pass
    return result
