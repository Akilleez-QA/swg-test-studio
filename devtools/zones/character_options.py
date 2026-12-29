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
    templates = table(shared, 'skill_template/skill_template')
    for row in templates:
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
    return dict(species=species, professions=professions, levels=levels,
                **supplemental(shared, actors.parents[2], templates))


def resolve(options, level, profession, species, sex):
    name = {'jedi':'force_sensitive'}.get(key(profession), profession)
    if type(level) is not int or level not in options['levels']:
        raise ValueError('Level outside the selected player level table')
    if name not in options['professions'] or sex not in options['species'].get(key(species), []):
        raise ValueError('Choose a supported profession, species and sex from character-options')
    return dict(level=level, body=species+'_'+sex, **options['professions'][name])


def supplemental(shared, server, templates):
    trees = {}
    skills_file = shared / 'datatables/skill/skills.tab'
    if skills_file.is_file():
        ordinary = {r['NAME'] for r in table(shared, 'skill/skills') if r['GOD_ONLY'] == '0'}
        for row in templates:
            if row['levelBased'] == '1' or row['strClassName'] or not row['template']:
                continue
            skills = row['template'].split(',')
            if set(skills) <= ordinary:
                trees[key(row['templateName'])] = [key(s) for s in skills]
    ranks = {}
    if (server / 'datatables/gcw/gcw_rank.tab').is_file():
        for row in table(server, 'gcw/gcw_rank'):
            for side in ('imperial', 'rebel'):
                title = key(row[side.title()+'Title'])
                if not title.startswith(side+'_'):
                    raise ValueError('Unexpected GCW rank title')
                ranks.setdefault(side, {})[title[len(side)+1:]] = {
                    'rank': int(row['Rank']), 'rating': int(row['MinRating'])}
    return dict(skill_trees=trees, gcw_ranks=ranks)


def profile(options, spec, root):
    """Resolve one complete setup before spending any registry."""
    profession = key(spec['profession'].lower())
    tree = spec.get('skill_tree')
    if profession in options['skill_trees']:
        if tree:
            raise ValueError('Select one supplemental skill tree')
        tree = profession
        profession = spec.get('base_profession') or 'commando'
    elif spec.get('base_profession'):
        raise ValueError('Use base_profession only with a supplemental profession')
    setup = resolve(options, spec['level'], profession, spec['species'].lower(), spec.get('sex','male'))
    skills = options['skill_trees'].get(tree, [])
    if tree and not skills:
        raise ValueError('Unknown supplemental tree')
    through = spec.get('through_skill')
    if through:
        if through not in skills:
            raise ValueError('Unknown skill in requested tree')
        skills = skills[:skills.index(through)+1]
    title = (spec.get('gcw_rank') or '').lower().replace(' ', '_')
    side = spec.get('faction')
    if title and not side:
        matches = [s for s, names in options['gcw_ranks'].items() if title in names]
        if not matches:
            raise ValueError('Unknown GCW rank')
        side = 'imperial' if 'imperial' in matches else matches[0]
    if side and side not in ('imperial','rebel'):
        raise ValueError('Unknown faction')
    if tree and tree.startswith('space_pilot_') and side and tree not in ('space_pilot_neutral','space_pilot_'+side):
        raise ValueError('Pilot and GCW faction differ')
    rank = options['gcw_ranks'].get(side, {}).get(title)
    if title and rank is None:
        raise ValueError('Unknown rank for this faction')
    items = spec.get('items', [])
    if not isinstance(items, list) or len(items)>32:
        raise ValueError('Use up to 32 inventory objects')
    server = Path(root or '.')/'dsrc/sku.0/sys.server/compiled/game'
    for item in items:
        if not isinstance(item,str) or len(item)>160 or not re.fullmatch(
                r'object/(?:tangible|weapon|armor|clothing)/[a-z0-9_/]+\.iff', item):
            raise ValueError('Invalid inventory object template')
        if not (server / item).with_suffix('.tpf').is_file():
            raise ValueError('Inventory template missing from selected server data')
    setup.update(tree=tree or 'none', skills=skills, items=items, faction=side or 'none',
                 rank=rank['rank'] if rank else 0, rating=rank['rating'] if rank else 0)
    return setup
