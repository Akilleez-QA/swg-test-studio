"""Generate M34 weapon evidence from matching local sources and server files.

Supply --sources containing dsrc, src and client-tools checkouts, --compiled
pointing to the server compiled/game directory, --output naming a new directory
and optionally --javap pointing to a JDK javap. No network or server required.
"""
import argparse
import csv
from functools import lru_cache
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile

SERVER = 'sku.0/sys.server/compiled/game/'
SHARED = 'sku.0/sys.shared/compiled/game/'
OUTPUTS = {
    'weapons.json': '5dd0b6bc788941428d51b5691ccdc9c636a37a243ead2e93e3f0b2741f1aa4e7',
    'certificates.json': '063fa634fed21faa6f549f373688801611d06011380499804d4569f8df8617a9',
    'slots.json': 'fdeec8504025bd4d3c456c9bda95c01dfc42d4fa5c1aee6466ddaa531967cbb5',
}
COMPILED = {
    'base_class.class': 'a49fbf8bf564e85830bb81f3a714e8f69028fd33b210c7d42b0ed77e3db1e435',
    'combat.class': '60a00622470a86c16d8660606ae5534309b729e055f11d79fd1b2c3a4f5fd1cf',
    'weapons.class': 'faf4d7a80c0c32fb5e366a4370713cfb94f0e9b25540590890fbe01cf5279c61',
    'master_item.iff': 'ecb2e049d139f19fc3f1ec714c1ab689e1ab885698897ec6b431b29aa2885bce',
    'weapon_stats.iff': '8137d3338fee891d1ffed5ef5df5f47215c6b47cc0534b590b63401f0900e6e6',
}


def require(condition, field):
    if not condition:
        raise ValueError('M34 mismatch: ' + field)


def arrangements(dsrc):
    # Slots are tied to these exact source revisions. Preserve explicit
    # absence as [] and leave every unknown descriptor unresolved.
    definitions = {
        'wearables/hold_both': ('1a758e4f34cbe9d4aea6fb42affa247be8fb3534', ['hold_r', 'hold_l']),
        'arrangement_default_weapon': ('3ca47c87c12c99866806a9fb76152543403ddf74', ['default_weapon']),
        'wearables/hold_r': ('7a2f0130f1110a6800b41027873c45e2641206a2', ['hold_r']),
    }
    slots, provenance = {'': []}, {}
    for name, (pin, values) in definitions.items():
        stem = 'abstract/slot/arrangement/' + name
        key = SHARED + stem + '.mif'
        path = dsrc / key
        if path.is_file():
            data = path.read_bytes()
            blob = hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()
        else:
            # Only sparse, tracked entries may substitute a pinned Git blob ID.
            args = ['git', '-C', str(dsrc), 'ls-files', '-t', '-s', '--', key]
            row = subprocess.check_output(args, text=True).split()
            require(len(row) == 5 and row[0] == 'S' and row[3:] == ['0', key], key)
            blob = row[2]
        require(blob == pin, key)
        provenance[name] = dict(path=key, sha=blob)
        slots[stem + '.iff'] = values
    return slots, provenance


def table(data):
    """Yield typed cells from the two digest-checked DTII/0001 tables only."""
    def size(pos):
        return struct.unpack_from('>I', data, pos)[0]

    require(data[:4] == data[12:16] == b'FORM' and data[8:12] == b'DTII'
            and data[20:24] == b'0001' and len(data) == size(4)+8 == size(16)+20, 'DTII')
    pos = 24
    blocks = []
    for tag in (b'COLS', b'TYPE', b'ROWS'):
        require(data[pos:pos+4] == tag, tag.decode())
        end = pos + 8 + size(pos+4)
        blocks.append(data[pos+8:end])
        pos = end
    cols, types, rows = blocks
    kinds = types[:-1].split(b'\0')
    require(pos == len(data) and len(kinds) == struct.unpack_from('<I', cols)[0]
            and len(kinds) == cols[4:].count(b'\0'), 'columns')
    offset = 4
    for _ in range(struct.unpack_from('<I', rows)[0]):
        row = []
        for kind in kinds:
            if kind.startswith(b's'):
                end = rows.index(0, offset)
                row.append(rows[offset:end].decode('latin1'))
                offset = end + 1
            else:
                require(kind[:1] in (b'h', b'i', b'b', b'e', b'f', b'v'), 'column type')
                row.append(struct.unpack_from('<i', rows, offset)[0])
                offset += 4
        yield row
    require(offset == len(rows), 'row length')


def generate(sources, compiled, javap='javap'):
    sources, compiled = Path(sources), Path(compiled)
    server = sources / 'dsrc' / SERVER
    shared = sources / 'dsrc' / SHARED
    pins = {}
    slots, provenance = arrangements(sources / 'dsrc')

    def read(path):
        data = path.read_bytes()
        pins[path.relative_to(sources).as_posix()] = hashlib.sha256(data).hexdigest()
        return data.decode('latin1')

    def binary(key):
        path = compiled / key
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        require(digest == COMPILED[path.name], key)
        pins['data/' + SERVER + key] = digest
        return data

    def inspect(name, option):
        key = ('script/' if name == 'base_class' else 'script/library/') + name + '.class'
        binary(key)
        return subprocess.check_output([javap, '-p', option, str(compiled / key)], text=True)

    base = inspect('base_class', '-constants')
    names = {int(i): n for n, i in re.findall(r'int (WEAPON_TYPE_\w+) = (\d+);', base)}
    constants = inspect('combat', '-constants')
    bits = {n: int(i) for n, i in re.findall(r'int (B_\w+) = (\d+);', constants)}
    code = inspect('combat', '-c')
    init = code.split('static {};')[-1].split('putstatic')[0]
    masks = list(map(int, re.findall(r'// int (\d+)', init)))
    src = read(server / 'script/library/combat.java')
    rows = src.split('int[] weaponTypeToBitValueMap =')[1].split('};')[0]
    flags = [re.findall(r'B_\w+', x) for x in rows.splitlines() if 'B_' in x]
    client = read(sources / 'client-tools/src/engine/client/library/clientGame/src/shared/object/WeaponObject.cpp')
    wt = re.findall(r's_weaponTypeToBitValueMap\[(WT_\w+)\]\s*=\s*([^;]+);', client)
    tdf = re.findall(r'^\s*(WT_\w+)\s*$', read(server / 'object/weapon_object_template.tdf'), re.M)[-14:]
    require(len(wt) == len(tdf) == len(masks) == len(names) == len(flags) == 14, 'weapon types')
    types = {}
    for i, name in names.items():
        require(sum(bits[x] for x in flags[i]) == masks[i] and re.findall(r'B_\w+', wt[i][1]) == flags[i], name)
        types[str(i)] = dict(id=i, name=name, client=wt[i][0], server=tdf[i], bit=bits[flags[i][-1]],
                             mask=masks[i], flags=flags[i], slots=[])

    @lru_cache(None)
    def resolve(root, key):
        require(key.startswith('object/') and '..' not in key.split('/'), 'template reference')
        path = root / (key[:-4] + '.tpf')
        if not path.is_file():
            return {}
        text = read(path)
        parent = re.search(r'^\s*@base\s+"?([^"\s]+\.iff)', text, re.M)
        row = resolve(root, parent[1]).copy() if parent else {}
        pattern = r'^\s*(weaponType|sharedTemplate|arrangementDescriptorFilename)\s*=\s*("[^"]*"|\w+)'
        for field, value in re.findall(pattern, text, re.M):
            row[field] = value.strip('"')
        return row

    templates = {}
    for path in sorted((server / 'object/weapon').rglob('*.tpf')):
        if 'base' in path.relative_to(server).parts:
            continue
        key = path.relative_to(server).with_suffix('.iff').as_posix()
        record = resolve(server, key)
        tag = record.get('weaponType')
        peer = record.get('sharedTemplate')
        desc = resolve(shared, peer).get('arrangementDescriptorFilename') if peer else None
        kind = tdf.index(tag) if tag in tdf else None
        arr = slots.get(desc)
        templates[key] = dict(type=kind, shared=peer, arrangement=desc, slots=arr)
        if kind is not None and arr is not None and arr not in types[str(kind)]['slots']:
            types[str(kind)]['slots'].append(arr)
    weapons = dict(build='M34 11349ea53798', types=types, bits=bits, templates=templates,
                   sourceDigests=pins.copy(), slotSources=provenance,
                   defaultWeapon='object/weapon/melee/unarmed/unarmed_default_player.iff',
                   forcePowerSentinel=-1, excludedObjVar='atmosphericFlight.missileLauncher')
    read(sources / 'src/engine/server/library/serverGame/src/shared/object/CreatureObject.cpp')
    read(server / 'script/library/weapons.java')
    inspect('weapons', '-constants')
    for field in (weapons['excludedObjVar'], 'species_restriction', 'factionrestricted.rebel',
                  'factionrestricted.imperial', 'dynamic_item.intLevelRequired', 'required_skill',
                  'required_level', 'secondary_restriction', 'newWeapon.coreLevel', 'weapon_level',
                  'combat.weaponCertified', 'forceRun_1', 'forceRun_2', 'hasColorCrystal', 'validateCrystalCount'):
        require(field in code, field)
    levels = read(server / 'datatables/combat/weapon_level.tab')
    rows = csv.reader(io.StringIO(levels), delimiter='\t')
    headers, limits = next(rows), next(rows)
    species = {k: int(v) for k, v in re.findall(r'(SPECIES_\w+)=(-?\d+)', limits[4])}
    level = {}
    for line, row in enumerate(rows, 3):
        if not row or not row[0]:
            continue
        rr = dict(zip(headers, row))
        level.setdefault(row[0], []).append(dict(
            line=line, weapon_level=int(row[2]) if row[2] else None,
            secondary_restriction=rr.get('secondary_restriction') or None,
            species_restriction=species[rr.get('species_restriction') or 'SPECIES_ANY']))
    prefix = 'datatables/item/master_item/'
    items = table(binary(prefix + 'master_item.iff'))
    stats = {row[0] for row in table(binary(prefix + 'weapon_stats.iff'))}
    static = {}
    for item in items:
        name, template = item[:2]
        if template.startswith('object/weapon/') or name in stats or item[2] == 1:
            require(name not in static, 'duplicate item')
            static[name] = dict(template=template, required_level=item[4], required_skill=item[5] or None,
                                weapon_stats=name in stats, templateResolved=template in templates)
    certificates = dict(
        build=weapons['build'], species=species, weaponLevelSource=level, master=static,
        unjoinedStats=sorted(stats-static.keys()),
        lookup=['species_restriction', 'factionrestricted.rebel', 'factionrestricted.imperial',
                'force_sensitive for lightsabers'],
        levelByKind={'dynamic': 'dynamic_item.intLevelRequired', 'static': 'required_level',
                     'other': ['newWeapon.coreLevel', 'weapon_level']},
        prefixByKind={'static': 'required_skill', 'other': 'secondary_restriction'},
        sourceDigests={k: v for k, v in pins.items() if not k.endswith('.tpf')})
    result = {}
    for key, obj in [('weapons.json', weapons), ('certificates.json', certificates), ('slots.json', provenance)]:
        options = dict(separators=(',', ':')) if key == 'slots.json' else dict(indent=2)
        data = (json.dumps(obj, **options) + '\n').encode()
        require(hashlib.sha256(data).hexdigest() == OUTPUTS[key], key)
        result[key] = data
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sources', 'compiled', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--javap', default='javap')
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise ValueError('output must be a new directory')
        result = generate(args.sources, args.compiled, args.javap)
        with tempfile.TemporaryDirectory(dir=args.output.parent) as folder:
            stage = Path(folder) / 'inventory'
            stage.mkdir()
            for key, data in result.items():
                (stage / key).write_bytes(data)
            stage.rename(args.output)
    except (OSError, ValueError, IndexError, KeyError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    for key, digest in OUTPUTS.items():
        print(digest, key)


if __name__ == '__main__':
    main()
