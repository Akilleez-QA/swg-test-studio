## Reviewing in-world observations offline

Import one anonymous cohort from a trusted recorder. The importer checks the saved measurements without launching a client or contacting a game server. The output opens in Studio's batch results reader and includes JUnit and `fleet-summary.json`.

```python
from pathlib import Path
from swg_test_studio.web_fleet.world import import_world

summary = import_world(Path("observations.json"), Path("review"), expected_sha=build_sha256)
```

Use the exact 64-digit lowercase build digest for `expected_sha`. Omit it only when a build comparison is unnecessary. For an in-memory check, call `summarize_world(data, expected_sha=build_sha256)`. Malformed input raises `ValueError`. Well-formed evidence with insufficient overlap or cleanup produces a failed report.

### How to read a result

- `peak_clients` counts native game loops advancing together inside checked HUD windows. The importer excludes stalled pairs and gaps over six seconds.
- `peak_world` counts the largest **same set of actors** observed together twice on one server process, with an advancing game clock. Both server query windows must fit entirely inside each actor’s advancing HUD intervals. A clean browser exit and two subsequent offline sweeps are required for each credited actor.
- `witness_ms` contains the two supporting query windows. Activity between the reads is unknown. This measure does not establish gameplay success or a sustained occupancy duration.
- `valid` counts actors verified individually. The entire cohort must qualify together for `passed`. Sequential sessions can pass individually and fail the joint check.

### Recorder contract

The UTF-8 JSON document has exactly four keys. Unknown fields, duplicate keys and files over 8 MiB are rejected. Use integer milliseconds on one aligned clock and half-open intervals throughout.

| Field | Required evidence |
|---|---|
| `schema` | The string `swg-world-v1` |
| `sha256` | The verified client build digest shared by the whole cohort |
| `clients` | 1–128 entries ordered by anonymous `actor` ordinal, starting at 1 |
| `ticks` | Up to 600 independent, ordered server observations |

Each client has exactly these fields.

| Field | Meaning |
|---|---|
| `actor` | One distinct, identity-bound session |
| `samples` | Pairs `[time_ms, cumulative_native_loop_count]` with increasing times and nondecreasing counters |
| `hud` | `[start_ms, end_ms]` for a checked, unobstructed game HUD. Stop at an ambiguous screen or logout. |
| `logout_ms`, `roster_ms`, `closed_ms` | Logout request, verified return to the same roster and confirmed client shutdown, in order |
| `clean` | Boolean from the browser shutdown check |
| `offline_ms` | Completion times of up to two independent full-server sweeps that began after shutdown and found this actor absent |

Each tick has `process` (a stable anonymous authority ordinal), `game` (the server tick), `window` (the enclosing query interval) and `actors` (distinct actor ordinals). Record a single authoritative read with all listed actors loaded, connected, active and present in the game world on that tick. Keep independent calls separate even if their timestamps match. A coordinator can conservatively use its request and reply times to enclose a remote read.

The producer must check actor identities, a successful native run, clear HUD state, the returning roster and direct server state before exporting. The importer validates internal consistency. It cannot authenticate a fabricated recording. Exclude account data, private identifiers, screen captures, console text, server addresses and paths.
