"""Offline only. Caller authenticates setup and resolves the same client's English STF.
Never inject this output into setup.json, exchange.evidence404 or observedLabel.
"""
from hashlib import sha256
from struct import unpack_from, error

PATH = 'string/en/skl_n.stf'
RANKS = tuple('expertise_me_carbine_damage_'+str(i) for i in range(1,5))

def _names(blob):
    # P10-172/formats172.py STF layout, with strict bounds and unique IDs/keys.
    if type(blob) is not bytes or not 13 <= len(blob) <= 16*1024*1024:
        raise ValueError
    magic, count = unpack_from('<I5xI',blob)
    if magic != 0xabcd or not 0 < count <= min(100000,(len(blob)-13)//20):
        raise ValueError
    pos, values, names = 13, {}, {}
    for _ in range(count):
        idx, _, size = unpack_from('<III',blob,pos)
        pos += 12
        if idx in values or 2*size > len(blob)-pos:
            raise ValueError
        values[idx] = blob[pos:pos+2*size].decode('utf-16le')
        pos += 2*size
    for _ in range(count):
        idx, size = unpack_from('<II',blob,pos)
        pos += 8
        if idx not in values or not 0 < size <= len(blob)-pos:
            raise ValueError
        name = blob[pos:pos+size].decode('latin1')
        if name in names:
            raise ValueError
        names[name] = values.pop(idx)
        pos += size
    if pos != len(blob):
        raise ValueError
    return names

def lookup404(setup, *, effective_path=None, effective_sha256=None, stf=None):
    """Take a trusted U1563 setup and independently verified effective resource metadata."""
    out = dict(trainedRank=None, key=None, lookup=None, matches=None, reason=None)
    def stop(reason):
        return dict(out,reason=reason)
    m = setup.get('m404') if isinstance(setup,dict) else None
    trained = m.get('trained') if isinstance(m,dict) else None
    if not isinstance(trained,list) or not all(isinstance(k,str) for k in trained):
        return stop('trained-readback-unavailable')
    seen = tuple(k for k in trained if k in RANKS)
    if not seen or seen != RANKS[:len(seen)]:
        return stop('no-contiguous-accuracy-readback')
    out.update(trainedRank=len(seen),key=RANKS[0])
    if effective_path != PATH or type(stf) is not bytes or not effective_sha256:
        return stop('effective-english-name-input-missing')
    if sha256(stf).hexdigest() != effective_sha256:
        return stop('effective-stf-digest-mismatch')
    try:
        value = _names(stf).get(RANKS[0])
    except (error,ValueError):
        return stop('malformed-stf')
    if not value or len(value)>128 or not value.isprintable():
        return stop('trained-name-key-unavailable')
    return dict(out,lookup=value,matches=value=='Weapon Accuracy')

# Offline English winner verified against the installed archive and name table.
# Does not attest to a live process opening the resource.
PB1 = '8d13a0b40dce4e78882f155306527081bd2646d2b544274c4c5f9937e04e2e4b'
def reference404(setup):
    fields=lookup404(setup)
    if fields['trainedRank']!=4 or fields['key']!=RANKS[0]:
        return None
    return dict(trainedRank=4,key=RANKS[0],resource=PATH,sha256=PB1,
                offlineLookup='Weapon Accuracy',selection=None,rendered=None)
