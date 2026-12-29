"""Read-only M34 data adapter. Call with the authorized compiled shared datatables root."""
from hashlib import sha256
from pathlib import Path
from struct import unpack_from

# C1156BATCH composed source projection, not the unmerged published skills blob.
SOURCE = {
    'skill/skills.tab': '2567b0ce54f9ed7de74d514f6364567ed5258590e79ae03b4bff20a68d428649',
    'expertise/expertise.tab': '002c0725476ccf945e0e6dc680b1590fcc6a62c733560cb5c29a5dbb15cbd6ab',
}
IFF = {
    'skill/skills.iff': '53eda19441bb4c504ed75b450d3bf9eab43d29cef1c04e5b9cbe023bf7daecca',
    'expertise/expertise.iff': '86c796b64fcceb7ff474fdfd0f4018620ed68602c4887e13e32700581ea52c2c',
}

def _rows(root, path):
    try:
        buf = (Path(root) / path).read_bytes()
    except OSError as exc:
        raise ValueError('missing-m34-' + path) from exc
    if sha256(buf).hexdigest() != IFF[path]:
        raise ValueError('digest-m34-' + path)
    # Only the two fixed DTII/0001 files above can reach this decoder.
    pos = 24
    def chunk(tag):
        nonlocal pos
        if buf[pos:pos+4] != tag:
            raise ValueError('layout-m34-' + path)
        n = unpack_from('>I',buf,pos+4)[0]
        pos += 8+n
        return buf[pos-n:pos]
    names = chunk(b'COLS')[4:-1].decode('latin1').split('\0')
    types = chunk(b'TYPE')[:-1].decode('latin1').split('\0')
    body = chunk(b'ROWS')
    rows, seen, offset = [], set(), 4
    for _ in range(unpack_from('<I',body)[0]):
        row = {}
        for key,kind in zip(names,types):
            if kind.startswith('s'):
                end = body.index(b'\0',offset)
                row[key] = body[offset:end].decode('latin1')
                offset = end+1
            else:
                row[key] = str(unpack_from('<f' if kind.startswith('f') else '<i',body,offset)[0])
                offset += 4
        if row['NAME'] in seen:
            raise ValueError('duplicate-m34-' + path)
        seen.add(row['NAME'])
        rows.append(row)
    if pos != len(buf) or offset != len(body) or len(names)!=len(types):
        raise ValueError('layout-m34-' + path)
    return rows

def read_m34(compiled_datatables):
    """Return (skills, expertise) in registry.read's list-of-string-dicts format."""
    skills = _rows(compiled_datatables,'skill/skills.iff')
    expertise = _rows(compiled_datatables,'expertise/expertise.iff')
    if {r['NAME'] for r in expertise} - {r['NAME'] for r in skills}:
        raise ValueError('missing-m34-expertise-skill')
    return skills, expertise
