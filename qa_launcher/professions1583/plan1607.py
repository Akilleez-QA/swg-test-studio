"""Offline A766 input join. No admission, runtime operations or measurements."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

if __package__:
    from . import registry, road1605, selector1591, train1605
else:
    import registry, road1605, selector1591, train1605

CHARACTERS = 'ad40a77db31f2ccc497a4add89eb5a920f994b0fad36a19e915d7d2b9c24e47e'


def _need(value, reason):
    if not value:
        raise ValueError(reason)


def _read(path, pin, role):
    try:
        data = Path(path).read_bytes()
    except (TypeError, OSError) as exc:
        raise ValueError('missing-' + role) from exc
    _need(sha256(data).hexdigest() == pin, 'digest-' + role)
    return data


def resolve(shared, compiled, progression, starter_file, characters_file, requested, player_template):
    """Join one trusted request. Raise ValueError before returning any partial setup."""
    stage = 'request'
    try:
        _need(type(requested) is dict, 'shape')
        spec = deepcopy(requested)
        _need(spec.get('equipment') is None, 'equipment-requires-separate-binding')
        _need(spec.get('tracks', []) == [], 'parallel-advancement-unsupported')
        _need(type(player_template) is str, 'character-template')
        stage = 'sources'
        digest = selector1591.PROGRESSION
        _need(digest == road1605.PROGRESSION == train1605.PROGRESSION, 'incompatible-modules')
        _read(progression, digest, 'progression')
        _read(starter_file, selector1591.STARTERS, 'starter')
        players = json.loads(_read(characters_file, CHARACTERS, 'characters'))['players']
        _need(player_template in players and players[player_template]['template'] == player_template,
              'character-unlisted')
        stage = 'registry'
        rows = registry.catalog(shared, compiled)
        entry = registry.plan(rows, spec, progression)
        key = entry['templateName']
        stage = 'starter'
        starter = selector1591.selection(entry, starter_file)
        _need(starter == [key, spec['creation'], entry['skills'][0]], 'starter-conflict')
        stage = 'road'
        road = None
        if 'progression' in spec:
            levels = spec['progression']
            _need(type(levels) is dict and set(levels) == {key} and type(levels[key]) is dict,
                  'single-primary-required')
            q = levels[key]
            _need('level' in q and not {'xp','bank'}.intersection(q), 'level-only-advancement')
            _need('skills' not in q or q['skills'], 'empty-skills')
            road = road1605.resolve(shared, compiled, spec)
            source = entry['progressionSources'][key]
            _need(road == (key, source['skills'], source['xpTypes'][0],
                           q['level'], q.get('maxLevel', q['level'])), 'source-conflict')
        stage = 'training'
        expertise = spec.get('expertise')
        if isinstance(expertise, dict):
            ledger = expertise.get('ledger', {})
            _need(type(ledger) is dict and not set(ledger)-{'earned','allocated','free'}
                  and all(type(n) is int and n >= 0 for n in ledger.values()), 'ledger')
        training = train1605.resolve(shared, compiled, progression, spec)
        if training is not None:
            _need(road is not None, 'primary-level-required')
            ranks = expertise if type(expertise) is list else expertise['trained']
            _need(all(k in entry['expertiseByName'] for k in ranks), 'training-conflict')
        return dict(setup=dict(profession=key, starter1591=starter, playerTemplate1597=player_template),
                    entry=entry, requested=spec, road=road, training=training,
                    requiredGameFeatures=players[player_template]['requiredGameFeatures'])
    except ValueError as exc:
        raise ValueError('plan1607-' + stage + '-' + str(exc)) from exc
    except (KeyError, IndexError, TypeError, OSError) as exc:
        raise ValueError('plan1607-' + stage + '-input-unavailable') from exc
