"""Offline checks only. Use the same shared and compiled roots as generate.py."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
if __package__:
    from . import generate,registry,m34,train1605
else:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import generate,registry,m34,train1605

def check(shared,compiled):
    if not __debug__:raise ValueError('assertions-required')
    rows=registry.catalog(shared,compiled)
    s,x=m34.read_m34(compiled)
    skill={v['NAME']:v for v in s}
    exp={v['NAME']:v for v in x}
    assert len(exp)==1093
    def reject(fn,*args):
        try:fn(*args)
        except ValueError:return
        raise AssertionError('unexpected acceptance')
    with TemporaryDirectory() as d:
        path=Path(d)/'curve'
        path.write_bytes(generate.generate(shared,compiled))
        def run(key,names,abilities=None):
            return train1605.resolve(shared,compiled,path,dict(template=key,creation=rows[key]['creationKeys'][0],
                  expertise=dict(trained=names,abilities=abilities or [])))
        count=0
        for key,row in rows.items():
            if not row['selectable']:
                reject(run,key,[])
                continue
            count+=1
            assert run(key,[]) is None
            starter=next(n for n in row['expertiseByName'] if exp[n]['TIER']==exp[n]['RANK']=='1'
                         and exp[n]['REQ_PROF'] not in ('all','trader') and not skill[n]['SKILLS_REQUIRED'])
            assert run(key,[starter])=='new String[]{"'+starter+'"},new int[]{'+','.join(map(str,row['expertiseTrees']))+'}'
            reject(run,key,[starter,starter])
            foreign=next(n for n in exp if exp[n]['TREE']!='30' and n not in row['expertiseByName'])
            reject(run,key,[foreign])
        assert count==12
        def line(key,n):return ['expertise_me_'+key+'_'+str(i) for i in range(1,n+1)]
        m='medic_1a'
        a=line('agility',4)
        poison=a+line('unarmed_damage',4)+line('poison_knuckle',1)
        burst=line('strength',4)+line('carbine_damage',4)+line('dueterium_rounds',1)+a[:3]+line('humanoid_crits',3)+a[3:]+line('burst',1)
        for names,cmds in ((poison,[]),(burst,['me_burst_1'])):
            assert run(m,names,cmds)=='new String[]{"'+'","'.join(names)+'"},new int[]{16,17,30}'
            reject(run,m,names[1:])
            reject(run,m,names[-1:])
        reject(run,m,poison,['me_burst_1'])
        reject(run,m,['me_burst_1'])
        for source,k,v in ((exp,'PREREQ_FACTION','unknown'),(exp,'REQ_PROF','trader'),
                           (skill,'GOD_ONLY','1'),(skill,'PRECLUSION_SKILLS','expertise')):
            old=source[a[0]]
            source[a[0]]=dict(old,**{k:v})
            reject(train1605._args,rows[m],a,skill,exp,45)
            source[a[0]]=old
        path.write_bytes(b'{}')
        reject(run,m,a)
        print('12 primary, 24 nonprimary, 1093 joined ranks, both Medic plans and exclusions passed')

if __name__=='__main__':check(*sys.argv[1:])
