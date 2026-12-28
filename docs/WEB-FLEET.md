# Web clients in Test Studio

Open **Web clients** from Library or Run & Results. The desktop and CLI use the same planner, reservations, worker checks and report format. Existing Studio tests, server tools, catalogs and replay commands still work independently.

## Choose the right queue

For the persistent shared service use [named worker assignments](../PULL.md). The web planner is for a separate authorized test deployment. It cannot add shared slots, assign testers or relax board, host or account limits. Its simulated concurrency measures reservations only. Keep the workspace and all reports outside the shared board tree. With `SWG_PULL_BOARD` set, Studio blocks the independent GUI, rehearsals, live runs, workers and quarantine recovery. You can inspect a plan or import an exported record offline.

## From the desktop

1. Choose **Create or edit plan…**. Start from the simulation template or open an existing JSON plan. Edit the client count and host budgets. The preview shows which resource limits each host, how many clients may overlap and how many waves the run needs.
2. Choose **Save new copy…**. The editor leaves the original file intact. **Inspect plan…** opens a saved plan. Neither action starts clients.
3. Choose **Review and run…**. A rehearsal needs no browser or target binding. Choose a new report folder, then **Start rehearsal**.
4. For a login or MULTI check, follow the build and host requirements below. Select each worker's local or SSH binding, review the plan and WASM digests and confirm the output folder. Choose **Start login checks**. Changes to the plan or targets require a fresh review.
5. Watch the progress display. **Cancel run** requests an orderly stop. Let cleanup finish and inspect the report. Search for a cohort or open its details in **Run & Results**. A failed or incomplete run may also have a report.

## Try it offline

Use Python 3.10 or newer from the unpacked source directory. The examples use a fresh private workspace and report folder. Give each subsequent run a new output path.

```sh
python3 swg-tests.py web-fleet template > example.json
python3 swg-tests.py web-fleet plan --file example.json
python3 swg-tests.py --workspace lab web-fleet rehearse --file example.json --output run-01
python3 swg-tests.py --workspace lab web-fleet claims
```

The example has 48 checks across two logical workers with 8 slots each. All three waves can pass while the client count stays at zero. Select `run-01/fleet-summary.json` in the Web clients window to see the scope, per-run status, and any failures. Open the selected run for the original Studio case view.

## What each result measures

| Mode | Work performed | How to read a peak |
| --- | --- | --- |
| simulation | Plan, reserve, release and publish reports without a browser | Peak reservations measure scheduler capacity. |
| login | Start independent game instances in isolated storage contexts in one disposable Chromium process per worker | Count overlapping instances with advancing native game counters at the login screen. |
| multi | Load panels in the Cekis MULTI client. A shared graphics context rotates the foreground. | Count panels that keep responding across the hold. One panel can be presented at a time on a single renderer. |
| import | Read completed native-test receipts from one pinned build | Client and world-input counts use only valid advancing intervals. Input alone cannot establish world arrival, successful actions or server identity. |
| world | Check anonymous in-game observations from a trusted operator | Count the same players present on two advancing server reads, each inside a verified active game interval. |

`peak_reserved` includes claimed capacity during a failed launch. `peak_clients` counts qualifying evidence. The live runner conservatively combines worker-local peaks and cross-host overlap guaranteed by coordinator timing. It never adds local maxima from unrelated intervals. A pass requires every requested case to pass and every launched worker to report cleanup. The login and MULTI probes do not sign in. Check authenticated gameplay separately with client and server observations.

## Prepare a real check

1. Review the game build and obtain its complete lowercase WASM SHA-256 independently of the running gateway. Run the matching private Source gateway on worker loopback. Pin the approved test galaxy separately in the coordinator’s trusted environment using `SWG_WEB_TEST_SERVER`. Use a canonical IPv4 address in a private, loopback or shared address range and a port from 1024 to 65535. Each remote worker must have the same target in its independent policy. There is no default. A plan cannot change the destination. The gateway must serve strong entity tags, a boot ID, Memory64 and the expected native archives. MULTI also needs its shared graphics and draw presentation build.
2. Choose a known host, use its normal admission controls, and budget the resources available for this job. Start small. Install Node 22 or later and an approved Chromium for the worker. The local macOS default is Google Chrome. The Linux default is the operator wrapper documented in [Web client workers](WEB-WORKER.md). Where required, run the whole coordinator under the site's job guard as well. An operator may select the approved local executable by absolute path through `SWG_CHROMIUM`. Remote workers always use their local policy.
3. Copy the simulation plan and change its kind to `login` or `multi`. Add `wasm_sha256` at the root and an integer `port` to every host. Use one host and one slot for the first check. Here is an example plan with an intentionally unusable placeholder digest. Substitute measured budgets, the gateway port and the reviewed digest before launch.

```json
{
  "schema": "swg-web-fleet-v1",
  "id": "first_login",
  "kind": "login",
  "wasm_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "clients": 1,
  "parallel": 1,
  "hold_s": 30,
  "timeout_s": 240,
  "stagger_ms": 1600,
  "hosts": [{
    "id": "worker_one",
    "port": 48001,
    "slots": 1,
    "cpu_cores": 2,
    "cpu_per_client": 1.5,
    "available_mib": 8192,
    "reserve_mib": 4096,
    "rss_per_client_mib": 2048
  }]
}
```

4. Preview the saved file and use the digest from the preview to prevent a changed plan from running. The preview hash covers the exact file bytes. Supply it to the launch command as `PLAN_DIGEST`.

```sh
# Example only. Replace with the authorized test galaxy, independent of the gateway port.
export SWG_WEB_TEST_SERVER=10.23.0.7:45001
python3 swg-tests.py web-fleet plan --file first.json
python3 swg-tests.py --workspace lab web-fleet run --file first.json --target worker_one=local --plan-sha256 "$PLAN_DIGEST" --output first-result
```

The command requires one unique binding per declared host. Replace `local` with an approved SSH configuration alias for a [remote worker](WEB-WORKER.md). A plan contains no executable commands, login data, alias bindings or user profiles. Keep the same workspace across coordinators that share workers. Give each destination one canonical alias. Separate local databases cannot coordinate access to the same hosts.


## Follow a run

During a live wave the CLI writes JSON lines. A `wave_progress` event groups slots by state and reports the time since those counts last changed. It samples every five seconds and repeats an unchanged state after 30 seconds. The counts help distinguish a stalled browser from a long startup. A worker indicating the expected build can still fail. A slot marked `reported` is awaiting worker closure and a finished slot can include a failure. Wait for the final report and exit code before accepting a run.

On Linux check the registered launcher and process accounting on the first run. Desktop Chromium can register a separate systemd scope. Confirm the actual browser and its renderers stay inside the resource budget or stop before increasing width. Record a separate check for each host. Do not treat the coordinator's resident memory as the cost of the browsers.

## Read the evidence

Open `fleet-summary.json` in the Web clients window. Open `batch-result.json` in Run & Results to inspect each check. A CI job can publish `batch-junit.xml` and preserve the report directory as a unit. The summary contains the measured peak, pass counts, cleanup, elapsed time, launch memory and startup latency. For live runs, `waves/wave_*.json` records the reservation, worker, admission result, observation times and native counters. Preserve failed waves as well as passes. An incomplete launch stops new work in the batch.

### MULTI foreground turns

The worker checks the selected panel every 40 ms and rotates after it observes that panel's own native frame counter advance. Each turn starts with a fresh baseline. Slow panels share a nominal 7.2-second round with a 1.2-second cap per turn. Early downloads get up to 200 ms. Actual delays can be longer. A gap of ten seconds or more fails the check. A final read can revoke success if a panel or its graphics context failed after its hold.

Open a case log for turn counts, the longest progress gap and the longest completed turn. New workers also include integer counters in each successful sample's `foreground` and separately under `failed_foreground` by zero-based panel index for failed cases. Only the successful samples contribute to the peak. A productive turn earned at least one advance. An unproductive turn can expire, end during loading or be preempted by an arriving panel. An unfinished or failed turn can leave the counts short of the total. Older receipts omit these diagnostics.

For an external recorder, use one of the following two commands. Supply a new output directory each time. Set `WASM_DIGEST` to the reviewed build's full lowercase SHA-256.

```sh
python3 swg-tests.py web-fleet import records/session-a records/session-b --expected-sha "$WASM_DIGEST" --output recorded-01
python3 swg-tests.py web-fleet world cohort.json --expected-sha "$WASM_DIGEST" --output in-game-01
```

The first command reads each native-test.mjs folder's `events.jsonl` and `result.json`. The reader verifies preload, counter advances, a matching build and session, and a clean browser exit. It counts world input separately. Use synchronized clocks across recorders. Keep the raw game logs private.

The second command accepts one [anonymous in-game cohort](WEB-WORLD.md). A passing cohort requires two reads of the same players together on a progressing game server. Every read must fall within each player's own advancing HUD samples. All actors must also return to the roster, close and clear two independent post-exit scans. This lets a site add its own authenticated test adapter without giving the launcher any account credentials. Individual gameplay assertions remain the responsibility of that adapter.

## Choose the next width

Start with one client. Increase one host at a time using repeated runs of the same build and mode. Set an acceptable startup latency before testing. Stop widening if startup, rendering, host headroom or cleanup fails. Keep the unsuccessful runs in the comparison.

```sh
python3 swg-tests.py web-fleet compare one-a one-b two-a two-b --minimum-repeats 2 --p95-ms 90000
```

The [width comparison](WEB-TUNING.md) uses verified completions per minute. It recommends the smallest qualifying width within 95% of the best measured throughput. Test each host independently before adding another worker. The planner bounds a single plan at 128 workers, 128 clients per worker and 16,384 total slots. The actual ceiling also depends on host budgets, admission controls and the service under test. Simulation measures the scheduler only.

## Stop and recover

Interrupt the coordinator once to stop dispatch and start shutdown. Keep the terminal open while the worker reports its exit. For a busy guard (75), retry only when the worker is free. For a health or policy refusal (78), diagnose the host first. Treat a timeout (124) as incomplete. Retain the result, worker state and guard log. A missing final receipt or an expired lease can leave the reservation quarantined.

```sh
python3 swg-tests.py --workspace lab web-fleet claims
python3 swg-tests.py --workspace lab web-fleet recover --owner "$WAVE_OWNER" --reason "$VERIFICATION_NOTE"
```

Check the worker for an outstanding process group, temporary profile and active test sessions before recovery. Use the exact owner from the claim and describe the checks you actually made. Recovery only records that verification and releases one quarantined reservation. It never terminates processes or reruns an interrupted job. Keep any site-specific account lease until the game-side cleanup has also passed.
