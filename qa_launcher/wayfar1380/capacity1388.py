"""Authenticated W1 capacity projection only. No selection or queue changes."""
from pathlib import Path
import json, sys
def summary(who,root,state,q,roles):
    if who!='W1':raise ValueError()
    held=list(q._held(state))+list(state['holds'].values())
    locks={lock for j in held for lock in j['locks']}
    # Never use the reserved desktop, even if a stale projection omitted its locks.
    locks.update(('surface:wine-swg','input:swg-console'))
    used={j['tester'] for j in q._held(state,testers=True)}
    surfaces=q.pull.configure(state['setup'])['surfaces']
    answer={}
    for tester in roles:
        if not state['members'].get(tester,{}).get('capabilities'):continue
        m=q.pull.member_ok(root,state,tester)
        if 'gui' not in m['capabilities']:continue
        if m['actor']!=tester:raise ValueError()
        free=any(s in surfaces and not locks.intersection(('surface:'+s.casefold(),
                 'input:'+surfaces[s].casefold())) for s in m['surfaces'])
        answer[tester]=dict(independent_surface_input=free,available=free and tester not in used)
    return answer

def main():
    if len(sys.argv)!=2:raise ValueError()
    root=Path(sys.argv[1])
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'jobs1366-studio'/'qa_launcher'))
    import driver1250
    driver1250.engine()
    import managed,beta264,fresh_queue
    from swg_test_studio.pull_board import TESTERS
    who,key=managed.select(root)
    if who!='W1':raise ValueError()
    def read():return summary(who,root,beta264.snapshot(root,who,key),fresh_queue,TESTERS)
    answer=read()
    if answer!=read():raise ValueError()
    print(json.dumps(answer,sort_keys=True))

if __name__=='__main__':
    try:main()
    except Exception:sys.exit('Capacity unknown. Preserve reservations.')
