"""Resolve ordinary character allocations against the selected game data."""
from pathlib import Path
from devtools.zones.character_options import catalog, table


def expertise_catalog(root):
    shared = Path(root)/'dsrc/sku.0/sys.shared/compiled/game'
    options = catalog(root)
    primary = {v['roadmap'] for v in options['professions'].values()}
    trees = {row['templateName']: [int(n) for n in row['expertiseTrees'].split(',')]
             for row in table(shared, 'skill_template/skill_template') if row['templateName'] in primary}
    if trees.keys() != primary:
        raise ValueError('Missing profession trees')
    active = {n for values in trees.values() for n in values}
    skills = {row['NAME']: row for row in table(shared, 'skill/skills')}
    points = [0]
    for row in table(shared, 'player/player_level'):
        points.append(points[-1]+int(row['expertise_points'] or 0))
    ranks = {}
    for row in table(shared, 'expertise/expertise'):
        name, tree = row['NAME'], int(row['TREE'])
        if tree not in active:
            continue
        skill = skills[name]
        if name in ranks or not name.startswith('expertise_') or int(skill['GOD_ONLY'] or 0):
            raise ValueError('Invalid expertise entry')
        previous = skill['PARENT']
        requires = list(filter(None, skill['SKILLS_REQUIRED'].split(',')))
        if int(row['RANK']) > 1:
            lower = name.rsplit('_', 1)[0]+'_'+str(int(row['RANK'])-1)
            if lower not in skills:
                lower = previous
            if lower not in requires:
                requires.append(lower)
        ranks[name] = dict(tree=tree, tier=int(row['TIER']), rank=int(row['RANK']),
                           level=int(row['PREREQ_LEVEL'] or 1), faction=row['PREREQ_FACTION'],
                           requires=requires, excludes=list(filter(None, skill['PRECLUSION_SKILLS'].split(','))),
                           modifiers=[v.split('=')[0] for v in skill['SKILL_MODS'].split(',') if v])
    return dict(trees=trees, points=points, ranks=ranks)
