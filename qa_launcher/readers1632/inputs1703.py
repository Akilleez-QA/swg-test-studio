"""Private, passive provenance only. Never discover a winner from candidate priority."""
from hashlib import sha256
import re
if __package__:
    from .scare1700 import HAND,DEVICES
else:
    from scare1700 import HAND,DEVICES

REV='fc24edd71f43e2fad4a1e79650d3f7deae2ec10f'
CLASSES={
 'script/event/halloween/trick_device.class':('6633d3c43749be6b6c2ce0ae6b4328d32b2ba571b43e752a50ca702b7b33c4de','d020ce1b08891a704e276f8077aba924e54b3f561e92d762dda249853e15a06f'),
 'script/library/event_perk.class':('b55cee109ac1a51550d2fc27cef1af44f406032bdf67b591492d533a30f6ad08','3c548e2948c0a381302c245b11ae0ff31b5354d4829bc959763e588b46d7bb2b')}
STF='string/en/event/halloween.stf'
REF='9f331ca880577bd74a6f8c2a8013c7a56fe117e9f0d279bac1f39e96f5a2d06a'
TEXT={'five_coins':'2ee377719d956488f1ce23ffcc825c121214ae60f5c29c8fac2e504380dd8f33',
      'six_coins':'dafe959f745c89a7d0ddf17bc5f9648854d4e40d5f957efe2917910424b8875a',
      'ten_coins':'97848277ec1c980958367f2d82951c7b60488367e9deff5ad3ff961db5080649',
      'twelve_coins':'121ed19790e28eecd4d755486f7b35321fd57be633679801cc66b91a2a2c3715'}
def digest(x):
    return isinstance(x,str) and bool(re.fullmatch('[a-f0-9]{64}',x))
def match1703(record,authenticate):
    # authenticate validates the chain to actual loaded bytes and original invocation.
    r=authenticate(record)
    if type(r)!=dict:return dict(issue='authentication',matched=None)
    j=r.get('job')
    if not isinstance(j,dict) or not all(j.get(k) for k in ('attempt','build','generation','session','actor','device','target','ordinal')):
        return dict(issue='job',matched=None)
    checks={}
    def compare(k,want,got):
        checks[k]=dict(expected=want,actual=got,matched=None if want is None or got is None else type(want)==type(got) and want==got)
    def winner(path):
        rows=[w for w in r.get('winners') or [] if type(w)==dict and w.get('path')==path]
        if len(rows)!=1:return {}
        w=rows[0]
        if w.get('job')!=j or w.get('loaded') is not True or w.get('effective') is not True or not w.get('source') or not digest(w.get('sha256')):return {}
        return w
    for path,(pin,overlay) in CLASSES.items():
        w=winner(path)
        compare(path+'.base',pin,w.get('base'))
        compare(path+'.overlay',overlay,w.get('overlay'))
        built=w.get('compiled')
        compare(path+'.class',built if digest(built) else None,w.get('sha256'))
    setup=r.get('setup') or {}
    m=(setup.get('data') or {}) if setup.get('job')==j else {}
    device=m.get('key')
    for k in ('actor','target','device'):compare(k,j[k],m.get(k))
    compare('projector.key',True,device in DEVICES if isinstance(device,str) else None)
    template,quality=DEVICES.get(device,(None,None)) if isinstance(device,str) else (None,None)
    compare('projector.template',template,m.get('template'))
    compare('projector.quality',quality,m.get('quality'))
    compare('projector.script',True,m.get('script'))
    for name in ('master_item','item_stats'):
        w=winner('datatables/item/master_item/'+name+'.iff')
        for key in (HAND,device):
            if not isinstance(key,str) or key not in (HAND,*DEVICES):continue
            rows=[v for v in w.get('rows') or [] if v.get('name')==key]
            v=rows[0] if len(rows)==1 else {}
            if name=='master_item':
                script='item.buff_click_item' if key==HAND else 'event.halloween.trick_device'
                compare(key+'.script',True,script in v['scripts'].split(',') if isinstance(v.get('scripts'),str) else None)
                if key!=HAND:compare(key+'.template',template,v.get('template_name'))
            elif key==HAND:compare('buff','scary_halloween_hand',v.get('buff_name'))
            else:compare(key+'.objvars',True,'int:item.projector='+str(quality) in v['objvars'].split(',') if isinstance(v.get('objvars'),str) else None)
    w=winner(STF)
    for key,pin in TEXT.items():
        vals=[v.get('text') for v in w.get('rows') or [] if v.get('key')==key]
        compare(key,pin,sha256(vals[0].encode()).hexdigest() if len(vals)==1 and type(vals[0]) is str else None)
    server=r.get('server') or {}
    measurement=(server.get('measure') or {}) if server.get('job')==j else {}
    t=measurement.get('tier')
    key={1:'six_coins',2:'twelve_coins'}.get(t) if type(t) is int else None
    for k,v in [('hand',True),('bonus',True),('endgame',True),('moonConfigured',False),('moonRunning',False)]:
        compare(k,v,measurement.get(k))
    compare('feedback','@event/halloween:'+key if key else None,measurement.get('feedback'))
    flags=[x['matched'] for x in checks.values()]
    return dict(checks=checks,matched=None if None in flags else all(flags),localizedWinner=w.get('sha256'),tier=t)
