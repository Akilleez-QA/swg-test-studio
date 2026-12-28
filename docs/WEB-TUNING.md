# Choose a measured web client width

Use a sweep to find the smallest group that delivers nearly all the verified checks per minute of the fastest reliable group. The comparison reads saved Studio summaries offline. It cannot start a browser, retry a failed run, raise a worker limit or edit a plan.

Studio uses a 95% threshold to favor the smaller allocation when two widths have similar throughput. Repeat measurements for each machine, client build and workload.

## Collect comparable runs

1. Set the startup latency budget and repeat count before starting. Choose a minimum of two independent launches per width. Use more repeats when host load varies.
2. Start with one client. Keep the same machine, browser, gateway, content revision, cache conditions, host limits and competing workload. Separate warm and cold trials. Keep the same host ID bound to the same physical worker throughout.
3. Use a single worker and one full wave for each trial. Set `clients` and `parallel` to the width under test. Hold time, startup spacing, timeout, mode and WASM digest must match across trials. Keep the normal [worker controls](WEB-WORKER.md) active.
4. Within the authorized capacity, try larger groups in stages. Stop on a failed verdict, incomplete overlap, missed startup budget or uncertain cleanup. Preserve the entire sweep, including failed attempts. Repeat testing under changed conditions as a new sweep.

Compare `login` and `multi` separately. Login checks cover the login screen. MULTI rotates the foreground panel, so its width counts responsive panels sharing a renderer. Neither result measures authenticated world sessions, simultaneous foreground draws or passed in-game scenarios.

## Read the comparison

From the Studio Python environment, supply a list of report folders or their `fleet-summary.json` files. The example uses a hypothetical 30-second startup budget and includes every saved run in the sweep.

```python
from pathlib import Path
from swg_test_studio.web_fleet.tuning import compare

reports = sorted(Path("my-sweep").glob("*/fleet-summary.json"))
result = compare(reports, p95_ms=30_000, minimum_repeats=2)
print(result["recommended_width"], result["stop_width"])
for row in result["widths"]:
    print(row["width"], row["verified_per_minute"], row["reasons"])
```

- **Startup latency** measures each client's time from its own starting marker to its first presenting marker. The worst run-level p95 must be at or below the supplied budget. This avoids averaging percentiles across trials. Staggering adds to elapsed time even when each client starts quickly.
- **Verified throughput** is 60 times the total number of verified client checks divided by total elapsed seconds across independent trials of that width. The denominator includes startup, the shared hold and cleanup. A slow run counts for all the time it used.
- **Eligibility** requires every run to pass, all requested clients to be valid, observed peak overlap to equal the full width, verified cleanup, consistent timing and a measured p95. A failure disqualifies that width and every wider group in the sweep, regardless of file order. Too few otherwise good repeats disqualify only that width.
- **Selection** uses the narrowest eligible group reaching at least 95% of the best eligible throughput. The peak breaks exact ties in favor of the smaller width. Only measured widths are considered.

| Field | Meaning |
| --- | --- |
| `recommended_width` | Smallest width at or above the 95% threshold, or `null` if none qualifies |
| `peak_width` | Width with the highest eligible verified rate, or `null` |
| `stop_width` | Lowest width with a failed or inconclusive attempt, or `null` |
| `widths` | Ordered trial counts, eligibility, throughput, worst available startup p95 and exclusion reasons |

For example, if widths 2 and 4 meet the budget and deliver 10 and 10.5 checks per minute, width 2 reaches 95% of the peak. If any width-4 run fails, the comparison excludes widths 4 and above. These numbers illustrate the rule only.

## Evidence limits

Use trusted, complete reports. The reader rejects duplicate run IDs, mixed settings, multiple workers or waves, malformed records, imports and simulations. Each summary may occupy at most 2 MiB. A missing verdict, missing latency, failed cleanup or missing overlap evidence prevents a width from qualifying. The comparison cannot detect omitted trials, edited summaries, overlapping experiments, host alias changes or cache differences. Keep the original run folders for inspection.

Treat the result as advice for the tested conditions. One repeated width can support only that observation. Recheck the host’s available resources before another run.

The offline tests use generated data.

```sh
python3 -B -m unittest discover -s tests -p test_web_fleet_tuning.py
```
