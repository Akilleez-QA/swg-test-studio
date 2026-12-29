from project import project,NAMES
r=dict(phase='inactive-before-roll',setup='synthetic',rolls=0,hunt903=[False,False,False,5,5,5,5])
def read(doc):
    return project(doc,authenticated_control=r,expected_setup='synthetic')
assert read(r)['percent']==dict.fromkeys(NAMES,5) and read(r)['all_five']
for value,answer in [(None,None),(4.99,False),(5.0,True)]:
    r['hunt903'][3]=value
    assert read(r)['all_five'] is answer
for key,bad in [('rolls',1),('phase','after'),('setup','changed'),('hunt903',[False]*7),
                ('hunt903',[False]*3+[5,5,5,float('nan')])]:
    before=r[key]
    r[key]=bad
    try:read(r)
    except ValueError:pass
    else:raise AssertionError(key)
    r[key]=before
try:read(dict(r))
except ValueError:pass
else:raise AssertionError('unbound')
print('Synthetic hunt control projection passed')
