"""Offline comparison against the independently authenticated M31 package and successor seal."""
import hashlib,json
from paired import need,digest,transition,CHANGE,NATIVE

def verify(parent,root,old_pin,new_pin,generation):
    def data(base,name,expected=None):
        path=base/name
        need(path.resolve(strict=True)==path and path.is_relative_to(base) and path.is_file())
        body=path.read_bytes()
        need(expected is None or digest(expected) and hashlib.sha256(body).hexdigest()==expected)
        return body
    def manifest(base,seal):
        need(digest(seal))
        doc=json.loads(data(base,'manifest.json',seal))
        for k,h in doc['local_evidence'].items():
            data(base,k,h)
        return doc
    left=manifest(parent,old_pin)
    right=manifest(root,new_pin)
    need(right['baseline_manifest']==old_pin and right['baseline_generation']==generation and digest(generation))
    need(right['unchanged_guard']==left['unchanged_guard'] and right['scenes']==left['scenes'])
    def load(base,m,key):
        name=key+'.json'
        return json.loads(data(base,name,m['local_evidence'][name]))
    old=lambda key:load(parent,left,key)
    new=lambda key:load(root,right,key)
    before=old('bindings')['expected_static']
    after=new('bindings')['expected_static']
    for name,expect in [('bindings',after),('inverse-bindings',before)]:
        x=new(name)
        need(x['expected_static']==expect and len(x['required_fields'])==24
             and set(x['required_fields'])==set(expect)|{'generation'})
    m=new('members')
    changes=m['changed_members']
    need(changes==right['changed_members'] and set(changes)==set(CHANGE) and not m['prior_absence'])
    rb=new('rollback')
    need(set(rb['exact'])==set(changes) and not rb['absent'] and rb['guard']==right['unchanged_guard'])
    need(new('inverse-target')==old('target') and m['predecessor']==generation)
    def index(base,spec,name):
        lines=data(base,name,spec['indexes'][name]).decode().splitlines()
        rows={k:v for v,k in (line.split('  ',1) for line in lines)}
        need(len(rows)==len(lines) and all(digest(x) for x in rows.values()))
        return rows
    for suffix in ('','-i5-index','-supplement'):
        a,b='before'+suffix+'.sha256','after'+suffix+'.sha256'
        need(rb['before_indexes'][a]==m['indexes'][a]==old('members')['indexes'][b])
        i=index(root,m,a)
        j=index(root,m,b)
        need(i==index(parent,old('members'),b))
        if not suffix:
            transition(before,after,changes,old('target'),new('target'),i,j)
            originals,updated=i,j
        need(i.keys()==j.keys() and all(originals[k]==i[k] and updated[k]==j[k] for k in i))
    for side,idx in [('inverse',originals),('forward',updated)]:
        base=root/'private/package'/side
        need({str(p.relative_to(base)) for p in base.rglob('*') if p.is_file()}==set(changes))
        for k,row in changes.items():
            mode='0755' if k==NATIVE else '0644'
            data_bytes=data(base,k,idx[k])
            need(row['install_mode']==mode and right['payload_hashes'][side+'/'+k]==idx[k])
            need(len(data_bytes)==row['bytes_after' if side=='forward' else 'bytes_before'])
            if side=='inverse':
                need(rb['exact'][k]==dict(bytes=len(data_bytes),mode=mode,sha256=idx[k]))
            elif k!=NATIVE:
                need(data_bytes[:8]==bytes.fromhex('cafebabe00000037') and after['build'].encode() in data_bytes
                     and before['build'].encode() not in data_bytes)
    data(root,'private/auto766.java.inc',after['auto766'])
    return True
