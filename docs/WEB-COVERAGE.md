# In-world view coverage

Use this optional offline reader when a host keeps several players connected while selecting one foreground view at a time. It reports server presence, successful view changes and concurrent foreground progress separately. The [world evidence check](WEB-WORLD.md) still requires its two server observations inside advancing HUD intervals. This reader cannot grant that verdict.

## Read a recording

Run the importer from the Studio directory. Supply the verified build digest and choose a fresh output folder. The command reads one local recording. It starts no clients, takes no host reservations and makes no server requests.

```sh
python3 swg-tests.py web-fleet import-coverage coverage.json --expected-sha "$WASM_DIGEST" --output coverage-review
```

The command uses the goal declared in the recording. Omit `--expected-sha` only when no independent build comparison is needed. The JSON event and exit status distinguish three outcomes.

| Event | Exit | Meaning |
|---|---|---|
| `fleet_result` | 0 | The recorded goal passed. |
| `fleet_result` | 1 | Evidence was readable and a failed report was saved. Check the actor and cohort results. |
| `error` | 1 | The recording, digest or destination was rejected. No new report was published. |

In Studio, open **Web clients → Import result…** and choose `fleet-summary.json` or `batch-result.json` inside the output folder. Keep the entire folder together if you move it. Studio checks the companion files and logs before showing the goal verdict. Use **Open in Run & Results…** to inspect individual actors and the final `coverage_goal` step. A failed group check remains visible even when all actors passed individually.

**Sampled residents** counts actors seen together before and after the view sequence and on each intervening server read. **Advanced** counts actors with foreground progress. **Returned** counts actors who advanced again after another view advanced on their surface. **Foreground peak** counts actors with overlapping progress intervals. Only that last number measures concurrent progress. The panel also shows cleanup, the build digest and any missing selections.

### Python API

```python
from pathlib import Path
from swg_test_studio.web_fleet.coverage import import_coverage, summarize_coverage

result = import_coverage(Path("coverage.json"), Path("coverage-review"),
                         expected_sha=verified_build_sha256)
print(result["sampled_residents"], result["advanced_actors"], result["peak_foreground"])
```

Use `summarize_coverage(data, expected_sha=verified_build_sha256)` to review a dictionary without writing files. Supply the full build digest for a pinned comparison. Both APIs reject malformed data with `ValueError`. Well-formed but insufficient evidence produces a failed result with zero trusted checks. The file importer publishes `fleet-summary.json`, a Studio `batch-result.json` and JUnit. Each actor has a result and the cohort has a separate goal check.

## Choose the goal before recording

| Goal | Required foreground evidence |
|---|---|
| `selected` | At least one view advances. Every actor selected in the recording advances on at least one visit. Unselected actors need only the common residence and cleanup checks. |
| `round_robin` | Every actor advances, another view advances on that same surface, then the original actor advances on a fresh visit. Merely splitting a selection into two records does not count. |
| `simultaneous` | All actors have advancing foreground sample intervals sharing one positive-duration overlap on independent surfaces. A host that draws one selected view has one surface. |

All three goals require the following evidence.

1. A trusted recorder binds each anonymous ordinal to one actor in the game world and one rendering surface. Each surface can present only one foreground view at a time. A single headless MULTI renderer has one surface even when it has many loaded views.
2. One authoritative process reports the actors together immediately before and after the recorded focus sequence on an advancing game clock. Use the nearest complete reads on that process. An actor must appear on both reads and every intervening sample from that process. Separate calls across processes never add up to a larger group.
3. Each actor returns to the verified roster after logout and has a clean browser shutdown. Two independent, complete post-exit sweeps find the actor absent.

## Synthetic example

This example uses invented counters, times and a placeholder digest. Save it as `coverage.json` to exercise the reader without a server.

```json
{
  "schema": "swg-coverage-v1",
  "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "goal": "selected",
  "clients": [
    {"actor":1,"surface":1,"ready_ms":1000,"logout_ms":17000,"roster_ms":18000,"closed_ms":19000,"clean":true,"offline_ms":[20000,23000]},
    {"actor":2,"surface":1,"ready_ms":1000,"logout_ms":17000,"roster_ms":18000,"closed_ms":19000,"clean":true,"offline_ms":[20000,23000]},
    {"actor":3,"surface":1,"ready_ms":1000,"logout_ms":17000,"roster_ms":18000,"closed_ms":19000,"clean":true,"offline_ms":[20000,23000]}
  ],
  "ticks": [
    {"process":1,"game":10,"window":[1250,1340],"actors":[1,2,3]},
    {"process":1,"game":23,"window":[14600,14640],"actors":[1,2,3]}
  ],
  "visits": [
    {"actor":1,"window":[2000,2400],"samples":[[2000,10],[2400,20]]},
    {"actor":3,"window":[12000,12400],"samples":[[12000,701],[12400,712]]}
  ]
}
```

The reader reports three sampled residents, two actors with foreground progress and one advancing view at peak. Actor 2 was never selected. No actor returned after another view advanced. The selected goal passes with two trusted checks. Changing only the goal to either stronger mode fails.

For a synthetic 48-view rotation, use the following mock recording. Each visit takes its own baseline. The two visits for each view are more than six seconds apart, so no progress is inferred during the time between them.

```python
import json
from pathlib import Path
from swg_test_studio.web_fleet.coverage import summarize_coverage

record = json.loads(Path("coverage.json").read_text(encoding="utf-8"))
ids = list(range(1, 49))
record["goal"] = "round_robin"
record["clients"] = [dict(record["clients"][0], actor=i) for i in ids]
for read in record["ticks"]:
    read["actors"] = ids
record["visits"] = []
for turn, actor in enumerate(ids * 2):
    start = 1500 + turn * 130
    record["visits"].append(dict(actor=actor, window=[start, start + 120],
                                 samples=[[start, 0], [start + 120, 1]]))
result = summarize_coverage(record)
assert result["passed"] and result["returned_actors"] == 48 and result["peak_foreground"] == 1
```

## Recorder contract

Use one aligned clock with positive integer milliseconds. Windows are half-open. The reading at the right boundary can close a measured interval. Two windows that touch have no overlap. Use only the fields in the example. Include every attempted turn and complete cohort scan, including failed or empty ones. Omitting failed attempts can produce misleading results.

- `clients` has 1–128 rows in consecutive actor order starting at 1. A surface number from 1 to 128 identifies an exclusive drawing context. Use a common number for all views sharing that context, including inactive views. `ready_ms` records confirmed in-world readiness. `offline_ms` has zero to two increasing completion times for sweeps begun after shutdown.
- `ticks` contains at most 4,096 ordered server query windows. Each entry identifies one stable authority ordinal and its game tick. Include every selected cohort member that was directly observed loaded, authoritative, connected, active and in the world under that authority in the same read. Each read must fit between the actor's readiness and logout to credit that actor. Keep separate calls separate even if their clock values match. A query that overlaps a focus boundary cannot bracket that side.
- `visits` contains at most 65,536 uninterrupted foreground selections in the game HUD, each with up to 32,768 `[time_ms, native_foreground_counter]` samples. End a visit on loss of foreground, context identity or clear HUD. Only an increase within one visit over at most six seconds earns progress. A stalled pair or longer gap earns none. Empty visits, single baselines and inactive background counters cannot establish progress.
- Use the exact 64-digit lowercase SHA-256 of the verified build. The UTF-8 document is limited to 8 MiB. Exclude credentials, account or character names, host identifiers, commands, screenshots and console logs. A trusted producer must validate identity and direct observations. The reader checks consistency and cannot authenticate a recording.

## Interpretation

`sampled_residents` is the largest common set on one authority at the qualifying reads. It does not establish uninterrupted presence between reads. `advanced_actors` and `returned_actors` count distinct actors. `never_selected`, `never_advanced` and `never_returned` list the anonymous actors missing each kind of evidence. Per-actor `progress_ms` and `increments` exclude stale and background intervals.

`peak_foreground`, `peak_actors` and `peak_window_ms` describe measured overlap between advancing counter samples. They cannot establish frame-perfect synchrony, GPU utilization or a successful gameplay action. `valid` counts actors meeting their individual requirements. Check `passed` for the joint goal. `trusted_checks` credits the two bracketing reads only when the entire goal passes. Raw counts remain visible on failure to aid diagnosis.
