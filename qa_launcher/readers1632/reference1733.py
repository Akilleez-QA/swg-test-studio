"""GU-19.2-010 Singing Mountain expected appearance policy only.

Inputs are resolved table identities. This module never chooses an asset,
derives a wearer from appearance or claims that an item was actually worn.
"""
SPECIES = ('Human', 'Rodian', 'MonCal', 'Wookiee', "Twi'lek",
           'Trandoshan', 'Zabrak', 'Bothan', 'Ithorian', 'Sullustan')
GENDERS = ('Male', 'Female')
COLUMNS = tuple(f'{gender} {species}' for species in SPECIES for gender in GENDERS)
_PAIRS = tuple(('shared_singing_mountain_clan_' + piece,
                'shared_wod_singing_mountain_clan_' + piece)
               for piece in ('hat_s01', 'hat_s02', 'mask_s01'))
KEYS = tuple(key for side in zip(*_PAIRS) for key in side)


def expected1733(key, column):
    """Exact indexed field only. Unknown identity is never a default."""
    if type(key) is not str or key not in KEYS:
        raise ValueError('unmapped Singing Mountain row')
    if type(column) is not str or column not in COLUMNS:
        raise ValueError('unmapped appearance column')
    original, alias = next(pair for pair in _PAIRS if key in pair)
    gender, species = column.split(' ')
    eligible = species not in ('Wookiee', 'Ithorian')
    return dict(key=key, column=column, species=species, gender=gender,
                original=original, alias=alias, crafted=key == alias,
                cell=':default' if eligible else ':block', eligible=eligible)


def reference1733():
    """Compare with W6's resolved rows by identity, never table offset."""
    return {key: {col: expected1733(key, col)['cell'] for col in COLUMNS}
            for key in KEYS}
