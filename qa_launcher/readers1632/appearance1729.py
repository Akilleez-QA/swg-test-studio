"""Passive projection of host-authenticated W8 records and actual table winners."""
from hashlib import sha256
from struct import error
PATH = 'datatables/appearance/appearance_table.iff'
HALO = 'object/tangible/wearables/hat/shared_hat_loveday_halo_02.iff'
WINGS = 'object/tangible/wearables/backpack/shared_back_love_day_11_hue_wings.iff'
ROWS = {
    'shared_jacket_gmf_01':'22644d559367a3b045774de364567adf9bc8b66f02abdd4016d74d469471b117',
    'shared_hat_loveday_halo_02':'6cf3bfebd56ca03bfe1cc12d1b3a882bae5517de4484ee5d84b3b32ad99590f8',
    'shared_back_love_day_11_hue_wings':'22010a424f3857296c48bfad8ea1b56944dbd0a926b55e3e2b44382abf29e017'}
COL = {'Male Human':1,'Female Human':2,'Male Ithorian':17,'Female Ithorian':18}

def winner(Table, b, record, role, key, col):
    out = dict(role=role, verified=False, sat=None, rows={})
    if not isinstance(record,dict):
        return dict(out, issue='winner unavailable')
    for field, expected in [('binding', b), ('role',role), ('path',PATH),
                            ('loaded',True), ('effective',True), (role,True)]:
        value = record.get(field)
        if value != expected or type(value) != type(expected):
            return dict(out, issue=field)
    data = record.get('bytes')
    if not isinstance(data,bytes) or not data or not __debug__:
        return dict(out,issue='winner bytes or parser unavailable')
    out.update(sha256=sha256(data).hexdigest(), origin=record.get('origin'))
    if not isinstance(out['origin'],str) or not out['origin'].strip():
        return dict(out,issue='origin')
    if out['sha256'] != record.get('sha256'):
        return dict(out,issue='sha256',reported=record.get('sha256'))
    try:
        t = Table(data)
        if (t.types != ['s']*21 or t.keys[0]!='Object Template Name'
                or any(t.keys[i]!=name for name,i in COL.items())):
            return dict(out,issue='columns')
        for name, digest in ROWS.items():
            matches=[r for r in t.raw if r[0].lower()==name.encode()+b'\0']
            if len(matches)!=1:
                return dict(out,issue=name,count=len(matches))
            row=matches[0]
            actual=sha256(b''.join(row)).hexdigest()
            out['rows'][name]=actual
            if name==key:
                out['sat']=row[col][:-1].decode('ascii')
            if actual!=digest:
                return dict(out,issue=name,expected=digest)
    except (AssertionError,IndexError,ValueError,error):
        return dict(out,issue='invalid DTII')
    return dict(out,verified=True)

def positive(n):
    return type(n) is int and n>0

def project(Table, raw, authenticate):
    """authenticate(raw) supplies one original job plus its scoped winning bytes."""
    out=dict(matched=None, render=None, expected=None, observed=None)
    try:
        r=authenticate(raw)
        b=r['binding']
        if (b['ordinary'] is not True or b['continuous'] is not True or
                not positive(b['actorLife']) or not all(b[k] for k in
                    ('actor','attempt','session','build','generation','window','recipeSession'))):
            return dict(out,issue='scope')
        e=r['equip']
        item=e['item']
        template=item['template']
        if (e['binding']!=b or any(e[k] is not True for k in ('current','complete'))
            or any(item[k] is not True for k in ('equipped','present','ready'))
            or item['parent']!=b['actor'] or not item['id'] or not positive(item['life'])
            or type(item['arrangement']) is not int or item['arrangement']<0
            or not positive(e['ordinal']) or template not in (HALO,WINGS)):
            return dict(out,issue='equip')
        if template==HALO:
            craft=r['halo1726']['craft']
            if (craft['matched'] is not True or not positive(craft['ordinal'])
                or craft['ordinal']>=e['ordinal']
                or any(craft[k]!=item[k] for k in ('id','life','template'))):
                return dict(out,issue='original crafted halo')
        name=e['sex']+' '+e['species']
        col=COL.get(name)
        if not col or (template==WINGS and col>2):
            return dict(out,issue='outside retained mapping')
        key=template.split('/')[-1][:-4]
        out.update(template=template,id=item['id'],life=item['life'],column=col)
        for role in ('loose','generated'):
            out[role]=winner(Table,b,r.get(role),role,key,col)
        a=r.get('appearance')
        if isinstance(a,dict):
            out['observed']={k:a.get(k) for k in ('column','selectedSat','tableSha')}
        if not all(out[k]['verified'] for k in ('loose','generated')):
            return dict(out,issue='table provenance')
        out['expected']=out['loose']['sat']
        if (not a or a['binding']!=b or any(a[k] is not True for k in
            ('current','complete','worn','effectiveLoose')) or a['id']!=item['id']
            or not positive(a['life']) or a['life']!=item['life']
            or not positive(a['equipOrdinal']) or a['equipOrdinal']!=e['ordinal']
            or not positive(a['ordinal']) or a['ordinal']<=e['ordinal']
            or a['tableSha']!=out['loose']['sha256']):
            return dict(out,issue='appearance binding')
        if not positive(a['column']) or not isinstance(a['selectedSat'],str) or not a['selectedSat'].strip():
            return dict(out,issue='missing selection')
        out['matched']=a['column']==col and a['selectedSat']==out['expected']
        if not out['matched']:
            out['issue']='observed column or SAT differs'
        return out
    except (KeyError,TypeError,ValueError,AttributeError) as exc:
        return dict(out,issue='missing or invalid input',field=str(exc) if isinstance(exc,KeyError) else None)
