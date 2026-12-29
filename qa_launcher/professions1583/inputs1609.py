"""Load one pinned portable A1602 family. No generation, caching or authorization."""
import hashlib
import json
import os
from pathlib import Path
import stat


class InputError(ValueError):
    """Public failure identifying the input without local paths or file content."""


_PINS = (
    ('weapons', 361752, '5dd0b6bc788941428d51b5691ccdc9c636a37a243ead2e93e3f0b2741f1aa4e7'),
    ('certificates', 143728, '063fa634fed21faa6f549f373688801611d06011380499804d4569f8df8617a9'),
    ('slots', 499, 'fdeec8504025bd4d3c456c9bda95c01dfc42d4fa5c1aee6466ddaa531967cbb5'),
    ('players', 27450, 'ad40a77db31f2ccc497a4add89eb5a920f994b0fad36a19e915d7d2b9c24e47e'),
)


def _read(path, name, size, digest):
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            raise InputError(name + '-file')
        flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0)
        with os.fdopen(os.open(path, flags | getattr(os, 'O_NONBLOCK', 0)), 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size != size:
                raise InputError(name + '-size')
            data = stream.read(size + 1)
    except InputError:
        raise
    except (OSError, ValueError, OverflowError):
        raise InputError(name + '-read') from None
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise InputError(name + '-pin')
    return data


def load(weapon_dir, characters_file):
    """Return new weapons, certificates, slots and full players document, or raise InputError."""
    try:
        root, chars = Path(weapon_dir), Path(characters_file)
    except (TypeError, ValueError):
        raise InputError('input-path') from None
    raw = {name: _read(chars if name == 'players' else root / (name + '.json'),
                       name, size, digest) for name, size, digest in _PINS}
    family = {name: json.loads(data) for name, data in raw.items()}
    w, c = family['weapons'], family['certificates']
    if w['build'] != 'M34 11349ea53798' or c['build'] != w['build']:
        raise InputError('family-build')
    if w['slotSources'] != family['slots']:
        raise InputError('family-slots')
    a, b = w['sourceDigests'], c['sourceDigests']
    shared = a.keys() & b.keys()
    if not shared or any(a[k] != b[k] for k in shared):
        raise InputError('family-sources')
    return family


def load_for_plan(weapon_dir, characters_file, plan, gear_request):
    """Bind a trusted W5 plan to a distinct W6 request. Return W10 catalog kwargs."""
    data = load(weapon_dir, characters_file)
    try:
        setup = plan['setup']
        player = setup['playerTemplate1597']
        role = setup['profession']
        source = data['players']['players'][player]
        if not (player == source['template'] == gear_request['playerTemplate']):
            raise InputError('plan-character')
        if not (type(role) is str and role and
                role == plan['entry']['templateName'] == gear_request['skillTemplate']):
            raise InputError('plan-profession')
        mask = plan['requiredGameFeatures']
        if type(mask) is not int or mask != source['requiredGameFeatures']:
            raise InputError('plan-features')
        for field in ('species', 'gender', 'race'):
            if type(gear_request[field]) is not int or gear_request[field] != source[field + 'Code']:
                raise InputError('plan-' + field)
    except (KeyError, TypeError, IndexError):
        raise InputError('plan-input') from None
    return {k: data[k] for k in ('weapons', 'certificates', 'players')}
