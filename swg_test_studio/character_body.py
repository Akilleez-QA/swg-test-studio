"""Same-ID body conversion inside an operator-supplied offline transaction.

No database discovery, connection, credential or fallback to account creation.
The operator must provide atomic visibility of both bindings in one transaction.
"""
from dataclasses import dataclass
from pathlib import Path

from devtools.zones.character_options import table
from .shared_character import Registered, Settings, require, resolve, token


@dataclass(frozen=True)
class BodyChange:
    actor: Registered
    settings: Settings
    assignment: str
    cluster: int
    group: int
    features: int
    source: int
    target: int


def _one(cursor, sql, **params):
    cursor.execute(sql, params)
    rows = cursor.fetchmany(2)
    require(len(rows) == 1)
    return tuple(rows[0])


def _check(cursor, change, expected):
    actor = change.actor
    key = int(actor.characterId)
    require(_one(cursor, 'SELECT group_id FROM cluster_list WHERE id=:cluster',
                 cluster=change.cluster) == (change.group,))
    require(_one(cursor, 'SELECT station_id,character_full_name FROM players '
                 'WHERE character_object=:actor', actor=key) == (actor.station, actor.name))
    require(_one(cursor, 'SELECT object_template_id,deleted FROM objects WHERE object_id=:actor',
                 actor=key) == (expected, 0))
    require(_one(cursor, 'SELECT station_id,character_name,character_type,enabled,template_id '
                 'FROM swg_characters WHERE cluster_id=:cluster AND object_id=:actor',
                 cluster=change.cluster, actor=key) == (actor.station, actor.name, 1, 'Y', expected))


def convert(root, change, *, offline_transaction, current, prepare, retain):
    """Convert both bindings or roll back. Keep the actor excluded until reloaded.

    offline_transaction(change) owns an exclusive serializable transaction and
    rolls back on any exception. current verifies live authority and exclusion.
    prepare validates or converts dependent state in the same transaction.
    retain durably preserves the original images and consumes the authorization.
    """
    require(type(change) is BodyChange and type(change.actor) is Registered
            and type(change.settings) is Settings)
    token(change.assignment)
    a = change.actor
    require(1 < int(token(a.characterId, r'[1-9][0-9]{0,18}')) < 2**63)
    require(all(type(n) is int and 0 < n < 2**32 for n in (a.station, change.cluster, change.group)))
    require(type(change.features) is int and 0 <= change.features < 2**32)
    require(all(type(n) is int and -2**31 <= n < 2**32 for n in (change.source, change.target)))
    require(change.source != change.target)
    body = 'object/creature/player/'+resolve(root, a, change.settings)['body']+'.iff'
    require(a.body != body)
    shared = Path(root)/'dsrc/sku.0/sys.shared/compiled/game'
    for row in table(shared, 'creation/species_account_features_restrictions'):
        if row['objectTemplate'] == body:
            mask = int(row['requiredGameFeatures'])
            require(change.features & mask == mask)
    require(current(change) is True)
    completed = False
    with offline_transaction(change) as cursor:
        for name, number in ((a.body, change.source), (body, change.target)):
            require(_one(cursor, 'SELECT id FROM object_templates WHERE name=:name', name=name) == (number,))
        _check(cursor, change, change.source)
        require(current(change) is True and retain(cursor, change) is True)
        require(prepare(cursor, change) is True)
        _check(cursor, change, change.source)
        require(current(change) is True)
        key = int(a.characterId)
        cursor.execute('UPDATE objects SET object_template_id=:target '
                       'WHERE object_id=:actor AND object_template_id=:source AND deleted=0',
                       dict(target=change.target, actor=key, source=change.source))
        require(cursor.rowcount == 1)
        cursor.execute("UPDATE swg_characters SET template_id=:target WHERE station_id=:station "
                       "AND cluster_id=:cluster AND character_name=:name AND object_id=:actor "
                       "AND character_type=1 AND enabled='Y' AND template_id=:source",
                       dict(target=change.target, station=a.station, cluster=change.cluster,
                            name=a.name, actor=key, source=change.source))
        require(cursor.rowcount == 1)
        _check(cursor, change, change.target)
        require(current(change) is True)
        completed = True
    require(completed)
    return body
