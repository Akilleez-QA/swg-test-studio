# Increase verified gameplay tests per minute

Lead with **qualifying tests per minute**. Divide distinct planned in-game checks with verified outcomes and cleanup by wall minutes from startup through final cleanup. Include time lost to stalls, failed attempts and retries. Report passes and failures separately. A reproducible defect is a test result. A timeout alone leaves the outcome unknown.

Freeze the case list and actor assignments before launch. Count each planned case and actor pair once. Require a distinct test purpose for each role. Retries, UI steps, repeated reads and copies of an easy case earn no extra credit. Keep blocked and unverified checks in the planned total. During a run, distinguish actors making fresh progress from those loading, queued or draining. Report the time left for cleanup.

Studio's [login and MULTI probes](WEB-FLEET.md) stop at the login screen. The steps below describe operating a separate, authorized gameplay adapter and checking its evidence in Studio. Preserve [worker admission limits](WEB-WORKER.md) and [shared board assignments](../PULL.md).

## What happened with 20 panels

One trial with a 30-minute budget and a shared renderer recorded **20 panels accepting input, 8 actors together on one server read, 5 verified walks and a peak of 1 walk in progress**.

| Elapsed | Observed result |
| --- | --- |
| 6 min | All 20 panels rendered and accepted distinct test input. |
| 7 min 2 s | A reverse pass confirmed each panel retained its own input and cleared it. |
| 15 min 55 s | The fifth character reached a clear heads-up display (HUD). |
| 18 min 10 s | Five short walks had position and stop evidence. |
| 23 min 53 s | The eighth character reached a clear HUD. |
| 26 min 16 s | All eight returned to their rosters. The first logout request had gone out 126 seconds earlier. |

The five recorded start-to-stop intervals were disjoint. Each actor moved 1.36–1.58 m horizontally and stopped. The remaining three actors completed preflight only. Three moves shared the same pair of server reads 25 seconds apart. Ten other observed actors held position. To attribute each move to one command, bracket it with its own reads. Never extend a two-second action to fill the server sampling interval.

In 81 of 1,135 measurement intervals with the same panel selected, both that panel and a background panel advanced draw and frame counters. Budget for background GPU work. Require separate evidence for input, visible progress and gameplay outcomes.

## Establish a repeatable baseline with SDCA

1. **Standardize.** Pin the client digest, server revision, scripts, assets and settings. Save the plan and define the required coverage, timing limits and reset for each case. Separate cold starts from warm returns.
2. **Do.** Run the baseline under the normal guard. Reserve time for the whole group to exit plus a safety margin. For example, 1,800 seconds less 422 for startup and 360 reserved for shutdown leaves 1,018 seconds. One queue serving 20 actors has about 51 seconds per actor for setup and assertions.
3. **Check.** Require the right build, actor and role, independent proof of the effect, unchanged assertion coverage, isolated input and complete cleanup. Inspect the entire job for context loss, pressure, paging and free disk. Keep every failed run.
4. **Act.** On a missed gate, stop intake, restore the last verified configuration and repeat the baseline. Only compare efficiency after the gates pass. The [width comparison](WEB-TUNING.md) measures probe throughput. Evaluate gameplay separately.

## Keep several cases moving

**Example for 30 slots.** Stage 60 ready cases. Refill to 60 below 45. Require the exact build, an eligible role, confirmed access and a tested reset that fits the remaining time. Recheck at dispatch. Adapt these example thresholds to measured consumption and preparation time.

* **One surface.** Assign one input writer. Start verified returning actors first. While one loads, select a ready actor, verify its identity and fresh HUD, perform one step and record the result. Rotate before idle timeout. Take a fresh counter baseline on return. End a visit on disconnect or an ambiguous HUD.
* **Independent surfaces.** To try four groups of five, give each group its own isolated page, input owner, actors, queue, captures and receipts within the allocation. Start with two groups. Interleave distinct harmless inputs and check every other view for leakage. Four groups sharing one selected canvas still have one surface.
* **Desktop isolation.** Use a dedicated virtual desktop or a tested canvas-local adapter. Even a keypress can request pointer lock. Block pointer lock, keyboard capture, fullscreen and host focus changes before dispatch. Never fall back to the operator's mouse or keyboard.

## Diagnose a low action rate

The trial completed 1,477 dispatches without a transport failure. From readiness to teardown the controller spent 23% of elapsed time inside dispatch, including explicit waits. The median gap between operations was 320 ms. The trace lacked enqueue times. Gaps could include UI settling, polling and operator work.

For root cause analysis (RCA), bind actor, surface, session, case, build and command to one timeline. Record readiness, queue entry, dispatch, receipt, effect and acknowledgement. Mark deliberate pacing. Count distinct actors with overlapping execution intervals after allowing for clock error. Never add peaks from different times. Keep unknowns in the attempted cohort.

Use this failure mode and effects analysis (FMEA) to decide which change to try first.

| Failure mode and effect | Discriminating check | Response |
| --- | --- | --- |
| Ready actors queue while a surface sits idle | Find eligible waiting work on a free surface with advancing frames. | Compare polling with a persistent worker awakened by new work. |
| Rendering stalls or actors go inactive | Check a fresh native advance in the same visit and direct server presence. | Shorten turns, reduce width or isolate another surface. Record disconnects as breaks. |
| A dialog covers the HUD or an action targets the wrong actor | Check identity, control and overlay on two advancing samples. Verify the expected effect and a stationary comparison actor. | Stop on ambiguity. Record intent before submission. Reconcile uncertain state before retrying. |
| Local focus or pointer capture interrupts the operator | Verify the isolated input path on selection, keypress and dialog close. | Stop input immediately on interference and isolate the worker. |
| Cleanup fails, making actor reuse unsafe | Compare issued logouts with verified roster returns, closures and offline scans. | Quarantine unresolved actors. Reserve more exit time for the next trial. |

## Improve one setting at a time with PDCA

1. **Plan.** Pick one change and define the rollback and decision rule in advance. For each surface, measure the fraction of idle time between actions when eligible work waited while that surface was free and advancing. Count overlapping waits on that surface once.
2. **Do.** Alternate serial and parallel dispatch over three matched pairs per worker. Use equally ready actors, independent surfaces and identical builds, checks and sampling.
3. **Check.** One proposed rule is that a share above 50% plus greater verified overlap in all three parallel runs supports a dispatch bottleneck. A lower share with most idle time spent waiting for actors or surfaces supports a readiness limit. Missing timings or mixed results leave the cause open.
4. **Act.** Keep a change only if qualifying tests per minute improve repeatedly after the same quality gates pass. Check peak action overlap, p95 time to first action, worst revisit delay and resource cost per qualifying test. Roll back regressions and retain their evidence. Promote a repeatable gain to the SDCA baseline before the next hill-climb step, such as changing actors per surface or startup spacing.

## Decide what the result proves

On the baseline build two personal waypoint meters showed **1% (1/100)**. Capture the tab, numerator and denominator. A different inventory meter showing 250 cannot establish a waypoint limit. On the matching candidate, test the last permitted entry, refusal of the next, deletion, replacement and persistence. Restore the original state.

An unrecognized command cannot prove a permission denial. Verify the command exists, the actor has the intended role, the expected denial appears and protected state stays unchanged. Missing controls, unavailable balance readings and unsupported commands leave their checks open.

For each actor verify logout, the matching roster, clean browser exit and two independent full-server sweeps showing absence. If the roster header shifts, recapture and verify the identity before reuse. Quarantine uncertain returns. Keep identities and raw captures private.

From the Studio root, set `WASM_DIGEST` to the independently verified build SHA-256 and import the [anonymous world](WEB-WORLD.md) and [view coverage](WEB-COVERAGE.md) records into new directories.

```sh
python3 swg-tests.py web-fleet world cohort.json --expected-sha "$WASM_DIGEST" --output world-review
python3 swg-tests.py web-fleet import-coverage coverage.json --expected-sha "$WASM_DIGEST" --output view-review
```

Read `peak_world` for joint server witnesses and `peak_foreground` for overlapping view progress. For action evidence, use a separate `swg-activity-v1` recording from a trusted adapter. Supply the build and a fresh run identifier (32 lowercase hexadecimal digits) from independent records.

Run the check from the Studio root. Get both expected values independently
from the approved build and run plan. A failed assertion returns a nonzero
exit status even if the recording proves useful work.

```sh
python3 swg-tests.py web-fleet activity activity.json --expected-sha "$WASM_DIGEST" --expected-run "$RUN_NONCE"
```

To use the same aggregate from Python, read the recording directly.

```python
from os import environ
from pathlib import Path
from swg_test_studio.web_fleet.activity import read_activity

result = read_activity(Path("activity.json"), expected_sha=environ["WASM_DIGEST"],
                       expected_run=environ["RUN_NONCE"])
print(result["qualified_per_minute"], result["qualified_outcomes"], result["passed_outcomes"])
print(result["peak_actions"], result["passed_jobs"], result["failed_jobs"], result["cleanup_ok"])
```

A failed check followed by a passing retry with clean exit yields one qualifying outcome, zero passed outcomes and two attempts. `peak_actions` requires overlapping, command-specific progress. `eligible_wait_ms` sums waits per job. `free_surface_wait_ms` counts each free surface with eligible waiting work once per millisecond. Two waiting surfaces can contribute at the same time. Check frame progress and intentional pauses separately before diagnosing a dispatch delay.

Under the [review workflow](TICKET-WORKFLOW.md), publish the complete, reviewed implementation after focused checks, verify the remote commit, link it in Jira and report the actual game coverage. Keep the ticket **In Progress** and add later evidence against the verified revision.
