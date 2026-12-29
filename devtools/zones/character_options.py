"""Resolve ordinary creation inputs from the selected server's source tables."""
import csv
import re
from pathlib import Path


def table(root, name):
    path = root / 'datatables' / (name + '.tab')
    with path.open(encoding='utf-8-sig', newline='') as stream:
        rows = csv.DictReader(stream, delimiter='\t')
        next(rows)  # engine column types
        return list(rows)


def key(value):
    if not isinstance(value, str) or not re.fullmatch('[a-z][a-z0-9_]{0,47}', value):
        raise ValueError('Invalid character option')
    return value


def catalog(root):
    dsrc = Path(root) / 'dsrc' / 'sku.0'
    shared = dsrc / 'sys.shared/compiled/game'
    actors = dsrc / 'sys.server/compiled/game/object/creature/player'
    species = {}
    for row in table(shared, 'creation/racial_mods'):
        for sex in ('male', 'female'):
            template = key(row[sex + '_template'])
            if not template.endswith('_' + sex) or not (actors / (template + '.tpf')).is_file():
                raise ValueError('Missing player template in selected server source')
            species.setdefault(template.rsplit('_', 1)[0], []).append(sex)
    levels = [int(r['level']) for r in table(shared, 'player/player_level')]
    if not levels or levels != list(range(1, len(levels)+1)) or levels[-1] > 90:
        raise ValueError('Invalid player level table')
    starters = {row['profession'] for row in table(shared, 'creation/profession_mods')}
    professions = {}
    for row in table(shared, 'skill_template/skill_template'):
        skill = row['template'].split(',')[0]
        match = re.fullmatch('class_([a-z0-9_]+)_phase1_novice', skill)
        if not match or row['levelBased'] != '1':
            continue
        name = key(row['strClassName'])
        if name == 'trader':
            name += '_' + match[1]
            base = 'crafting_artisan'
        elif not row['startingTemplateName']:
            continue
        else:
            base = {'entertainer':'social_entertainer', 'medic':'science_medic',
                    'smuggler':'combat_brawler'}.get(name, 'combat_marksman')
        if base not in starters or name in professions:
            raise ValueError('Unsupported or ambiguous starter data')
        professions[name] = dict(roadmap=key(row['templateName']), skill=key(skill), starter=base)
    if not species or not professions:
        raise ValueError('No creation options in selected server data')
    return dict(species=species, professions=professions, levels=levels)


def resolve(options, level, profession, species, sex):
    name = {'jedi':'force_sensitive'}.get(key(profession), profession)
    if type(level) is not int or level not in options['levels']:
        raise ValueError('Level outside the selected player level table')
    if name not in options['professions'] or sex not in options['species'].get(key(species), []):
        raise ValueError('Choose a supported profession, species and sex from character-options')
    return dict(level=level, body=species+'_'+sex, **options['professions'][name])
