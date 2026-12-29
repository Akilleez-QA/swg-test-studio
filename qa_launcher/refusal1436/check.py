"""Synthetic protocol and Python boundary tests, with no game connection."""
import ast,json,sys,subprocess,tempfile,shutil
from pathlib import Path
from integrate import adapt
base=Path(sys.argv[1])
src=adapt(base)
here=Path(__file__).parent
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)
    for name in ('test.mjs','labels.json'):shutil.copy(here/name,p/name)
    for name in ('release1198.mjs','pins1403.json','qa_launcher/plans.json'):
        (p/name).parent.mkdir(exist_ok=True)
        shutil.copy(base/name,p/name)
    for name,body in src.items():(p/name).write_text(body)
    subprocess.run(['node',str(p/'test.mjs')],check=True)
ns={}
for name in ('fresh_create.py','fresh_operator.py'):
    tree=ast.parse(src[name])
    calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and ast.unparse(n.func).endswith('p13_refusal')]
    assert len(calls)==1
    if name=='fresh_create.py':
        for n in tree.body:
            if isinstance(n,ast.FunctionDef) and n.name=='p13_refusal' or isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=='_REFUSALS':
                exec(compile(ast.Module([n],[]),name,'exec'),ns)
allowed=ns['p13_refusal']
for _,_,value in json.loads((here/'labels.json').read_text())+[['','','creation-refused-other']]:
    assert allowed('Controller-P13-367','entertainer367','W3',value)
    assert not allowed('Controller-P13-367','entertainer367','W8',value)
    assert allowed('Controller-P13-219','chronicles219','W8',value)==(value in ('species-permission','creation-refused-other'))
for v in (None,[],{},'other','name_declined_in_use'):
    assert not allowed('Controller-P13-367','entertainer367','W3',v)
print('19 exact P13 categories, alternatives, malformed and spent frames, both Python gates checked')
