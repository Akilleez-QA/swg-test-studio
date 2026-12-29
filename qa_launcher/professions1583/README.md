# Ordinary disposable profession evidence

Run `python3 -IB qa_launcher/professions1583/check.py` from a checkout. The synthetic test checks identity, ordered components, isolation between jobs, missing measurements and outcome separation. It requires no game connection.

Use `registry.catalog(shared_datatables, compiled_datatables)` with the approved matching game export. Compiled skills and expertise are required. The M34 adapter rejects stale files. `registry.plan(rows, conditions, crosswalk_path)` uses a progression file generated locally using only the five matching files below. Keep the source data outside this repository. A different generation requires reviewed source bindings.

| Family | Primary templates or tracks | Offline support |
| --- | --- | --- |
| Combat | bounty_hunter_1a, commando_1a, force_sensitive_1a, medic_1a, officer_1a, smuggler_1a, spy_1a | Exact primary and skill path |
| Entertainer | entertainer_1a | Includes Heal, Sprint and the three Encore Heal ranks |
| Trader | trader_0a domestic, trader_0b structures, trader_0c munitions, trader_0d engineering | Separate primary and tree binding |
| Additional tracks | Three mutually exclusive pilot paths, politician, chronicles | Separate progression on a primary subject |
| Historical | 14 alternatives and five migration rows | Inventory only, excluded from ordinary starts |

Supply exact template and ordinary creation outfit. Optional tracks require their own progression criteria. Preserve separate species entitlement checks. The launcher must authenticate the signed plan, submitted starter, confirmed roster, current actor and setup receipt before calling compose1591.compose. Supply requested setup inputs separately from observed effects. Production dispatch requires a compatible registered recipe and a server readback for that case. No live capability or gameplay verdict follows from this offline matrix.

## Reproduce from your own data

Set `SHARED` to the source export's `sku.0/sys.shared/compiled/game/datatables` directory and `COMPILED` to the compiled export's corresponding datatables directory. Set `OUTPUT` to an unused private filename outside the checkout. The source directory must contain `creation/profession_mods.tab`, `skill_template/skill_template.tab` and `player/player_level.tab`. The compiled directory must contain `skill/skills.iff` and `expertise/expertise.iff`. See the exact hashes in registry.py, progression1584.py and m34.py. The original two skill and expertise source tabs are unnecessary.

Run from the repository root with Python 3.10 or later.

```sh
python3 -IB qa_launcher/professions1583/generate.py --shared-datatables "$SHARED" --compiled-datatables "$COMPILED" --output "$OUTPUT"
python3 -B - "$SHARED" "$COMPILED" "$OUTPUT" <<'PYTHON'
import sys
from qa_launcher.professions1583 import registry
rows = registry.catalog(sys.argv[1], sys.argv[2])
entry = registry.plan(rows, {"template":"trader_0b","creation":"crafting_artisan"}, sys.argv[3])
print(len(rows), entry["templateName"], entry["firstSkill"])
PYTHON
```

Expected SHA-256 is `abdca190f500dfb43ad1dc90d61681d9c665dfad7a983745786215244adcfece`. The example prints `36 trader_0b class_structures_phase1_novice`. The generator rejects other builds and refuses to overwrite existing files. Keep the output local.

### Ordinary creation inputs

Run here with Python 3.9+ and a new local output directory outside the checkout.
Use full matching SWG-Source dsrc (90300187) and src (d0cd99e0) exports.
Sparse users need both GameServer.cpp and SpeciesRestrictions.cpp at the paths
in generate1597.py. Use the progression.json from generate.py above.

```sh
python3 -IB generate1597.py --dsrc "$DSRC" --src "$SRC" --output "$OUT/characters.json"
python3 -IB selector1591.py --shared-datatables "$SHARED" --compiled-datatables "$COMPILED" --progression "$OUT/progression.json" --output "$OUT/ordinary1591.json"
```

Use only players for ordinary creation. Pass the local ordinary1591.json path
to selector1591.selection with a resolved registry entry. The sealed runtime
bound check expects this generated file alongside the staged selector.
Neither inventory authorizes a launch. Keep all generated data local.

### Offline progression and expertise compilation

Run from this directory against the same matched tables used by generate.py.

```sh
python3 -IB check_road1605.py "$SHARED" "$COMPILED"
python3 -IB check_train1605.py "$SHARED" "$COMPILED"
```

Use road1605.resolve(shared, compiled, requested) for the primary road.
train1605.resolve(shared, compiled, progression_path, requested) returns
training arguments or None for no ranks. Use the same registry request.
Only the reviewed Medic road has a release specialization. The server must
support the corresponding authenticated setup and read back actual ranks,
level and equipment before use. Keep observed effects separate.

### Weapon, certification and combat evidence

Provide the same matched source roots under SOURCES as dsrc, src and
client-tools (71012840). SERVER_GAME is the matched server compiled/game
directory containing script and datatables. Supply a JDK javap executable.
Use a new output directory. For sparse MIFs the generator checks tracked
skip-worktree blob IDs. That check cannot confirm runtime occupancy.

```sh
python3 -IB generate_weapons.py --sources "$SOURCES" --compiled "$SERVER_GAME" --javap "$JAVA_HOME/bin/javap" --output "$OUT/weapons"
```

From this directory, inputs1609.load(weapon_dir, characters_file) verifies
all four generated inventories including slots. Pass its weapons, players
and certificates entries to result1584.project_combat with gear1597,
combat1597 and the catalog returned by combat1597.catalog1597 from the
matched command_table, command_table_ground and combat_data IFF bytes,
in that order. The trusted host must authenticate the original setup and
independent action selection together, including lease, actor, attempt,
item lifetime, recipe and generation. The compatible setup must include
context.after.combat.weapon with type, weaponValid and atmospheric.
Neither an equipped item nor a requested command proves selection.
Keep action responses and effects separate from this projection.

### Bind an approved ordinary starter

Run python3 -IB check_plan1607.py "$SHARED" "$COMPILED" "$OUT/characters.json".
Use plan1607.resolve(shared, compiled, progression, starter_file,
characters_file, requested, player_template) with authenticated recipe inputs.
Only its setup fields belong in the ordinary creation plan. Road and training
arguments require separate matching server support.

starter1607.patch is a cumulative adapter for the compatible C766 operator
with fresh_create.py, fresh_create.mjs and fresh_operator.py. Check with
patch --dry-run -p1 at that host root before applying to an inactive copy.
Install professions1583 there with both generated ordinary1591.json and
characters.json. Bind the same setup in the signed requirements before
scheduling. Provide verified owner feature bits for restricted templates.
Include the modules and local input hashes in the host release seal.
Use capture1607.recover on the anchored original directory and check
verify_character against authenticated before and after measurements.
Do not authorize play on an inventory entry or creation receipt alone.

### Bounded Medic receipt

The compatible server supplies profession1611 on the original Medic setup
envelope. Apply receipt1611.patch to an inactive matching C766 exchange
and install receipt1611.py beside fresh_exchange.py. Preserve the original
4096-byte envelope and its digest. Call split1611 only after verifying that
envelope. Use the first view for strict setup checks and the second for the
private evidence join. Preserve partial observations and missing values.
This decoder alone cannot establish readiness or authorize a command.

### Matched Medic host

On the compatible inactive successor, apply receipt1611.patch first and
setup1620.patch second. Stage holds1620.py and receipt1611.py with the
exchange. Run python3 -IB render1620.py "$SOURCE" "$VERIFIED_GENERATION"
"$NEW_DIRECTORY" and check both generated deltas against that release.
Only the independently verified successor may accept measured stable levels
40 through 43. Never use the requested level in place of the observed value.

Place strike1577.py and selection1618.py together on the host import path
with the compatible fresh_exchange. At the single original receive site,
use trace, burst = witness.receive(u1611=True) only with the extended
producer. Keep burst private. Call selection1618.project1618 with the
trusted original loader, result1584 and verified combat inputs above.
Missing selection stays unknown. A selected action does not prove a hit.

### Compose the combined reader

Run join1625.join(shore, exchange_bytes, professions_path, bridge).
Use the verified shore module map including its intermediate diagnostic,
the exact observer exchange bytes and exchange1577.patch bytes.
For a host already at the verified strike exchange, omit bridge.
Use the returned exchange, diagnostic, receipt and reason modules together.
The intermediate shoreline diagnostic must never overwrite the final one.
No live configuration or generation is selected by this function.
