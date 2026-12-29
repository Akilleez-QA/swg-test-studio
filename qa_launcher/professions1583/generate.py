"""Generate the M34 progression input locally from matching user-supplied exports."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import sys

if __package__:
    from . import m34, progression1584 as xp, registry
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import m34, progression1584 as xp, registry


def generate(shared, compiled):
    rows = registry.catalog(shared, compiled)
    skill_rows, _ = m34.read_m34(compiled)
    lookup = {row['NAME']: row for row in skill_rows}
    level_path = 'player/player_level.tab'
    raw = (Path(shared) / level_path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != xp.PINS[level_path]:
        raise ValueError('source-' + level_path)
    levels = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')), delimiter='\t')
    next(levels)
    curve = [{field: int(row[field]) for field in ('level','xp_required','expertise_points')}
             for row in levels if row['level']]
    source_root = 'sku.0/sys.shared/compiled/game/datatables/'
    pins = {key: registry.PINS[key] for key in ('skill_template/skill_template.tab',
                                               'creation/profession_mods.tab')}
    pins[level_path] = hashlib.sha256(raw).hexdigest()
    pins.update(m34.IFF)
    data = {
        'sources': {('data/' if name.endswith('.iff') else '') + source_root + name:
                    {'sha256': pin} for name, pin in pins.items()},
        'levels': curve, 'templates': {}, 'skills': {}
    }
    for name, row in rows.items():
        kind = 'primary' if row['selectable'] else 'parallel' if not row['strClassName'] else 'nonselectable'
        data['templates'][name] = dict(template=name, kind=kind,
                                       levelBased=row['levelBased'], progression=row['skills'])
        for key in row['skills']:
            s = lookup[key]
            values = {k: s[k] for k in ('XP_TYPE','SKILLS_REQUIRED','PRECLUSION_SKILLS')}
            values.update({k: int(s[k]) for k in ('XP_COST','SKILLS_REQUIRED_COUNT')})
            data['skills'][key] = values
    xp.sources(data)
    return (json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=True) + '\n').encode('ascii')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shared-datatables', type=Path, required=True)
    parser.add_argument('--compiled-datatables', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True, help='new file outside the source tree')
    args = parser.parse_args()
    try:
        data = generate(args.shared_datatables, args.compiled_datatables)
        with args.output.open('xb') as dest:
            dest.write(data)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(hashlib.sha256(data).hexdigest())


if __name__ == '__main__':
    main()
