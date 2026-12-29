"""C1596 pure ground combat component. No dispatch or implied permission to attack."""
import hashlib
import struct

PINS=('e930dda3eff146a21c0f9d244861153fc22ba055e811d2836846744d37093ef8',
      'ac6c4d405ec58c11e0d6523abe3eff4398f8a5bfda355f6e831d6f7fe206af5e',
      'c6b5c9eb29cfb31664438f0abf642b65de8607d1003feb765a0cd8c62d620c68')

def _word(n):
    return type(n) is int and -(1<<31)<=n<1<<32

def mask1597(valid,invalid,weapon_type,weapons):
    """The server tests the whole effective type mask. Invalid bits take precedence."""
    if not (_word(valid) and _word(invalid) and type(weapon_type) is int and
            0<=weapon_type<14 and isinstance(weapons,dict)):return None
    types=weapons.get('types')
    t=types.get(str(weapon_type)) if isinstance(types,dict) else None
    if not isinstance(t,dict) or type(t.get('id')) is not int or t['id']!=weapon_type:return None
    m=t.get('mask')
    if not _word(m) or m<=0:return None
    return not (invalid&m) and bool(valid&m)

def _rows(data,pin,keys):
    if hashlib.sha256(data).hexdigest()!=pin:raise ValueError('combat-source-drift')
    pos=24
    def chunk(tag):
        nonlocal pos
        if data[pos:pos+4]!=tag:raise ValueError('combat-chunk')
        length=struct.unpack_from('>I',data,pos+4)[0]
        pos+=8+length
        return data[pos-length:pos]
    cols=chunk(b'COLS')[4:-1].decode('latin1').split('\0')
    types=chunk(b'TYPE')[:-1].decode('latin1').split('\0')
    body=chunk(b'ROWS')
    if len(cols)!=len(types) or any(cols.count(k)!=1 for k in keys):raise ValueError('combat-column')
    offset=4
    for _ in range(struct.unpack_from('<I',body)[0]):
        row={}
        for name,typ in zip(cols,types):
            text=typ.startswith('s')
            end=body.index(b'\0',offset)+1 if text else offset+4
            if name in keys:
                row[name]=body[offset:end-1].decode('latin1') if text else struct.unpack_from('<i',body,offset)[0]
            offset=end
        yield row
    if offset!=len(body):raise ValueError('combat-tail')

def catalog1597(command,ground,combat):
    """Trusted M34 server bytes only. Do not alias command names or guess duplicate winners."""
    commands={}
    for buf,pin in zip((command,ground),PINS):
        for row in _rows(buf,pin,('commandName','validWeapon','invalidWeapon','characterAbility','scriptHook')):
            commands.setdefault(row['commandName'],[]).append(row)
    result={}
    for act in _rows(combat,PINS[2],('actionName','overloadWeapon','weaponType','specialLine','hitType')):
        key=act['actionName']
        matches=commands.get(key,[])
        if key in result or len(matches)!=1:
            result[key]={'gap':'command-ambiguous' if matches else 'command-unresolved'}
        else:
            result[key]={**matches[0],**act}
    return result

def verify(requested,observed,weapons,catalog):
    """Check a bound ordinary ground command/weapon pair only, never authorize execution."""
    checks=[]
    def result(status,field=None,expected=None,actual=None):
        if field:
            checks.append(dict(component='combat',field=field,requested=expected,observed=actual,
                               ok=False if status=='invalid' else None,reason=status))
        return dict(ok=status in ('verified','skipped'),status=status,firstMissing=field,checks=checks,effects=[])
    if requested is None:return result('skipped')
    key=requested.get('command') if type(requested) is dict else None
    row=catalog.get(key) if type(key) is str and key and type(catalog) is dict else None
    if not row:return result('missing','command-source')
    if 'gap' in row:return result('missing',row['gap'])
    if row.get('commandName')!=key or row.get('actionName')!=key:return result('invalid','command-binding')
    o=observed if type(observed) is dict else {}
    if o.get('tangible') is not False:return result('missing','ordinary-branch',False,o.get('tangible'))
    ability=row.get('characterAbility')
    if type(ability) is not str:return result('missing','ability-source')
    if ability and o.get('abilityKey')!=ability:return result('missing','ability-key',ability)
    gates=[('weaponValid',True),('atmospheric',False),('gearVerified',True)]
    if ability:gates.append(('ability',True))
    for k,expected in gates:
        v=o.get(k)
        if type(v) is not bool:return result('missing',k,expected)
        if v is not expected:return result('invalid',k,expected,v)
    raw=o.get('weaponType')
    if type(raw) is not int or not 0<=raw<14:return result('missing','weapon-type')
    use=o.get('overloadApplied')
    if type(use) is not bool:return result('missing','overload-branch')
    if use and row['overloadWeapon']<=0:return result('invalid','unexpected-overload')
    # Invalid objWeapon can cause the native script to use the current weapon.
    # Do not infer that exceptional branch from a missing data record.
    if not use and row['overloadWeapon']>0 and o.get('currentFallback') is not True:
        return result('missing','current-fallback')
    expected=row['weaponType'] if use and row['specialLine']!='no_proc' else raw
    actual=o.get('effectiveType')
    if type(actual) is not int:return result('missing','effective-type',expected)
    if actual!=expected:return result('invalid','effective-type',expected,actual)
    verdict=mask1597(row['validWeapon'],row['invalidWeapon'],actual,weapons)
    if verdict is None:return result('missing','weapon-mask')
    if not verdict:return result('invalid','weapon-mask',True,False)
    checks.append(dict(component='combat',field='weapon-mask',requested=True,observed=True,ok=True,reason='matched'))
    return result('verified')

def outcome1597(binding, observation):
    """Original verified stream projection only. No eligibility, ACK or time-based hit inference."""
    def answer(reason,ack=None,event=None):
        return dict(reason=reason,ack=ack,outcome=event)
    if type(binding) is not dict or type(observation) is not dict:return answer('unobserved')
    for key in ('attempt','generation','actor','command','weapon','target'):
        if type(binding.get(key)) is not str or not binding[key] or binding[key]!=observation.get(key):
            return answer('different-'+key)
    seq=binding.get('sequence')
    if type(seq) is not int or not 0<seq<2**32 or type(observation.get('sequence')) is not int or observation['sequence']!=seq:
        return answer('different-sequence')
    if observation.get('sent') is not True:return answer('send-unconfirmed')
    ack=observation.get('command_result')
    if type(ack) is not int or not 0<=ack<=255:return answer('ack-unobserved')
    if ack!=0:return answer('command-rejected',ack)
    if observation.get('continuous') is not True or observation.get('attributed') is not True:
        return answer('attribution-unresolved',ack)
    # base_class.java COMBAT_RESULT_* 12773-12789. Secondary prose
    # (including DEBUFF) never becomes a successful primary hit here.
    code=observation.get('combat_result')
    if code is not None:
        if type(code) is not int or not 0<=code<len(RESULTS):return answer('outcome-unrecognized',ack)
        event=RESULTS[code]
        if event=='generic':return answer('generic-only',ack)
        return answer('observed',ack,event)
    return answer('outcome-unobserved',ack)

RESULTS=('miss','hit','block','evade','redirect','counter','fumble','lightsaber-block',
         'lightsaber-counter','lightsaber-counter-target','generic','out-of-range',
         'posture-change','tethered','medical','buff','debuff')
