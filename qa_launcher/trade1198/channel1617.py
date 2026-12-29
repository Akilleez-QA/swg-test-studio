"""Scoped original-pair transport. Invoked only inside the existing checked exchange."""
def channel1617(inner,stamp,identity,op,permit,proof,phase,prior,arm,serial,last,incoming,publish,read):
    fields=permit.split('|')
    giver=fields[2]=='give1198'
    base={'request.permit':permit,'creation.proof':proof}
    if op=='begin':
        _need(set(os.listdir(inner))==set(base) and identity()==stamp)
        return [stamp,None,False]
    _need(type(last) is list and len(last)==2 and all(re.fullmatch('[0-9a-f]{64}',h) for h in last)
          and last[0]!=last[1] and last[0 if giver else 1]==hashlib.sha256(permit.encode('ascii')).hexdigest())
    prefix='|'.join(['T1198',fields[4],fields[5]]+last)+'|'
    supply=prefix+'supply'
    allowed=set(base)|{'setup.used','pair.arm','pair.used','setup.json','cast.json'}
    allowed.update({'read.1.json'} if giver else {'cast.arm','cast.used','read.2.json'})
    _need(type(prior) is dict and set(prior)<=allowed)
    names=set(os.listdir(inner))
    _need(set(base)<=names<=allowed and set(prior)<=names)
    expected={'setup.used':permit,'pair.used':supply}
    if 'cast.arm' in names:
        _need(not giver and 'cast.arm' in prior)
        expected['cast.used']=prior['cast.arm']
    result=dict(base)
    for leaf in sorted(names-set(base)):
        if leaf.endswith('.arm'):
            value=read(leaf)
            _need(prior.get(leaf)==value)
        elif leaf=='cast.used':
            _need(leaf in expected)
            value=incoming(leaf,expected[leaf])
        else:
            value=incoming(leaf,expected.get(leaf))
        _need(value is not None)
        result[leaf]=value
    _need(all(result[k]==v for k,v in prior.items()) and identity()==stamp)
    if op=='arm':
        _need(result==prior and set(os.listdir(inner))==names)
        if phase=='pair':
            _need(set(result)==set(base)|{'setup.used'} and arm==supply)
        else:
            _need(not giver and phase=='cast' and set(result)==set(base)|{'setup.used','pair.arm','pair.used','setup.json'}
                  and re.fullmatch(re.escape(prefix)+'[0-9a-f]{64}\\|[0-9a-f]{64}\\|[0-9a-f]{64}',arm)
                  and arm.split('|')[-2]==hashlib.sha256(result['setup.json'].encode('ascii')).hexdigest())
        publish(phase+'.arm',arm)
        result[phase+'.arm']=arm
    _need(identity()==stamp and all(read(k)==v for k,v in result.items()))
    return [stamp,json.dumps(result,sort_keys=True,separators=(',',':')),False]
