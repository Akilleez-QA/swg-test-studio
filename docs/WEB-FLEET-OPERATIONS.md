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

## What changed across two hosts

In a later trial, one worker ran four isolated input contexts of five actors each. A second worker ran ten actors on one input context. The game server saw all 30 active in 22 consecutive samples spanning at least 530.595 seconds. One actor then went inactive. A later 30-actor reading during logout belongs to teardown. Samples cannot establish continuous activity between reads.

| Measurement | Observed | How to use it |
| --- | --- | --- |
| First boot to last ready panel on the 20-client host | 344.992 s before overlapping starts, 141.367 s afterward | Start independent contexts in parallel. Serialize admissions within each context. Individual median readiness rose from 14.829 s to 15.837 s. |
| Concurrent input on that host | Four dispatch streams, two overlapping successful inputs at peak during the full group interval | Measure command intervals. A dispatcher may be checking status or waiting for a fresh frame. |
| Time inside successful commands excluding explicit waits and status checks | 379.968 out of 2,825.767 available context-seconds, or 13.45% | Record readiness and handoff time per context. Review, safety holds and rendering take time too. |
| Case review on that host | 33 observed, 3 partial, 16 blocked and 8 held out of 60 planned | Retain the operator’s classification. Observations can share evidence. Verify the assertion, effect and cleanup separately before awarding a pass. |
| Ten-client host | Two membership commands per actor, 20 expected denials | These checks cover the nonmember path only. Check the positive path with qualified actors. |

Four acknowledged returns initially timed out during loading. Further observations showed the expected HUD without another login. Preserve the original timeout and record the later recovery separately. A slow frame also let shortcut windows open while a slash stayed in the chat editor. A transport acknowledgement could not prove the command had been sent.

The next trial took 405.056 seconds from first boot to last ready panel, including a 258.105-second gap after the first panel became ready. The host reported pressure while the fleet itself had no swap use or new memory limit events. Keep the entire interval in the timing. Compare host and worker pressure before adding clients. Honor the [worker disk reserve](WEB-WORKER.md#protect-profile-space) on every volume used for profiles, swap and reports. Move large builds and completed evidence away from the active worker.

## Run the next case as soon as its input is available

1. Freeze a distinct case and two follow-ups for each eligible actor. For 30 actors this is 90 cases. Replace held cases only with independent work and keep their original receipts.
2. [Preview the queue](WEB-QUEUE.md) for a pinned run and build. Reserve the chosen case under the coordinator lock after rechecking the snapshot. Keep one writer per input surface.
3. Confirm the actor, its selected in-game view and fresh advancing frames. In a headless host, focus the owned frame and its canvas inside the document only. Never redirect the desktop pointer. For chat, require an empty field and the intended visible draft before submitting once. Stop on an unexpected panel, item action or uncertain submission. [Review the draft evidence](WEB-DRAFTS.md) against the independent plan.
4. Capture the effect and the restored HUD. Prepare the next actor during offline comparison of the prior evidence. Advance on another free surface whenever the current one is blocked. Track the time from the last command to a verified handoff separately from the time between handoff and the next action.
5. Budget for the slowest return. In the 20-client trial, 17 returned to a verified roster and three required browser closure. A closed profile can leave an actor loaded on the server. Record which routes succeeded, verify full unload and identity, then recheck before reuse.

## Establish a repeatable baseline with SDCA

1. **Standardize.** Pin the client digest, server revision, scripts, assets and settings. Save the plan and define the required coverage, timing limits and reset for each case. Separate cold starts from warm returns.
2. **Do.** Run the baseline under the normal guard. Reserve time for the whole group to exit plus a safety margin. For example, 1,800 seconds less 422 for startup and 360 reserved for shutdown leaves 1,018 seconds. One queue serving 20 actors has about 51 seconds per actor for setup and assertions.
3. **Check.** Require the right build, actor and role, independent proof of the effect, unchanged assertion coverage, isolated input and complete cleanup. Inspect the entire job for context loss, pressure, paging and free disk. Keep every failed run.
4. **Act.** On a missed gate, stop intake, restore the last verified configuration and repeat the baseline. Only compare efficiency after the gates pass. The [width comparison](WEB-TUNING.md) measures probe throughput. Evaluate gameplay separately.

## Keep several cases moving

**Example for 30 slots.** With 30 cases assigned, keep 60 follow-ups ready. Refill each actor’s queue as a case retires. Require the exact build, an eligible role, confirmed access and a tested reset that fits the remaining time. Recheck at dispatch. Adapt these example thresholds to measured consumption and preparation time.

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
| Cgroup `MemoryHigh` clamp below a rig's working set causes zram thrashing | Check per-unit `MemoryCurrent` vs `MemoryHigh`, Memory PSI, kernel `sy` CPU and swap-out rate. | Set `MemoryHigh=infinity` and neutral `CPUWeight=100` for headless rigs (`~8.6–9.2 GiB` per 6-client rig); live unclamping dropped Memory PSI from `56.4%` to `0.00%` without restarting clients. |
| Long-lived operator sessions slow turns while browser calls stay fast | Measure browser command latency separately from operator turn gap, step count and context tokens. | Rotate bloated operator sessions (`>100k` tokens or `~150` steps) into fresh contexts with a short state handoff while leaving browsers live in world (`10×–20×` turn-latency reduction). |
| 3D terminal raycasts miss or cascading radial submenus close on click | Compare 3D click vs Target HUD right-click, `aim` before `click`, and keyboard digit keys. | Open world terminal radials via Target HUD right-click (`right:380:22` at `1024×768`), always `aim:x:y` before `click:x:y`, and select submenu entries with keyboard digit keys. |

## Scaling sustained live fleets to 30–42 clients

The measurements below come from a sustained multi-rig live campaign running **7 headless browser rigs (42 clients)** against a **single dedicated game server host**. Treat these numbers as calibration baselines for similar hardware; re-measure on each machine and client build.

### Separate server and client hosts

* Host the single game server and database on a dedicated machine separate from the browser worker host so server simulation and PostgreSQL never compete with headless Chromium rendering.
* Route loopback gateway UDP traffic through a relay that buffers initial pre-connect packets until the upstream socket pairs cleanly.
* When compiling server images for a different host CPU architecture, build natively on the target CPU and include compiled template lists and data trees (`build/templates.sql`, `dsrc`, `serverdata`).

### Staged ramp-up and disjoint port hygiene

* Ramp clients in small waves (for example, one 6-client rig at a time, opening 2 tabs per step over ~5 minutes), checking GPU VRAM and temperature after every pair.
* Assign disjoint non-ephemeral loopback port blocks to each 6-client rig and verify zero ephemeral socket collisions (`ss -tan`) before starting gateways.

### Avoid silent cgroup `MemoryHigh` throttling

* A 6-client headless Vulkan/ANGLE Chromium rig naturally holds **`~8.6–9.2 GiB` RAM**.
* Automatic per-unit `MemoryHigh` clamps below that working set force aggressive zram/swap thrashing, driving `>50%` Memory PSI, `>30%` kernel `sy` CPU and 10-second screenshot timeouts.
* Removing artificial `MemoryHigh` clamps (`MemoryHigh=infinity`, neutral `CPUWeight=100`) dropped Memory PSI from **`56.4%` to `0.00%` live**, kernel `sy` CPU from `34%` to `11%`, and swap-out to `0` with zero client restarts. Keep real hardware safety, thermal and fault monitors active.

### Measured 42-client hardware footprint

Measured on a **32-thread CPU, 124 GiB RAM, 16 GiB GPU** client host connected to a dedicated server host:

| Resource | Per 6-client rig | Total at 7 rigs / 42 clients | Bottleneck status |
| --- | ---: | ---: | --- |
| Client host RAM (`124 GiB`) | `8.6–9.2 GiB` | `89 GiB` used (`35 GiB` avail, **`0.00%` Mem PSI**) | Ample headroom |
| Client host VRAM (`16.4 GiB`) | `1.0–1.9 GiB` | `11.7 GiB` used (`4.5 GiB` free, `33°C`, `30–38%` GPU) | Comfortable headroom |
| Client host CPU (`32` threads) | `~4.5–5` threads | `~95%` busy (`load 73–78`, **`45–47%` CPU PSI**) | **Primary hardware limiter** |
| Dedicated game server | Minimal | `load 6.3–6.9`, `82–90 GiB` RAM avail | Ample headroom |

**CPU threads saturate before RAM or 16 GiB VRAM.** Measure sustained qualifying checks per hour before widening past the CPU knee.

### Rotate bloated operator contexts (`10×–20×` turn-latency win)

In sustained AI-driven fleets, the **#1 throughput bottleneck** can be operator context growth rather than host hardware. In one live profile across 7 rigs:

* Headless browser actions stayed steady at **`5.6–9.7 s`** across every rig.
* Long-running operator sessions (`417–535` steps, `122k–227k` tokens/turn) degraded to **`101–168 s` per turn**.
* Fresh sessions (`130–146` steps, `35k–43k` tokens/turn) ran **`41–54 s` per turn** and completed more game actions in 15 minutes than all five older rigs combined.

Rotating bloated operator sessions (`>100k` tokens or `~150` steps) into fresh contexts with a concise state handoff (seat, active check, current location) while leaving all Chromium browsers running untouched in world reduced median turn latency to **`7–10 s`** (`10×–20×` faster), raised seats active within 120 seconds from `24/42` to `40/42`, dropped median action gap to `44 s`, and tripled 10-minute throughput (**`36 → 108` checks/hr**) immediately. Across the full `511`-ticket live audit (`2,749` total checks, 7 rigs / 40 active seats), sustained throughput peaked at **`240/hr` (10 m)**, **`218/hr` (30 m)**, and **`207/hr` (60 m)**.

* **Always terminate before spawning:** stop the bloated operator context *before* starting its fresh replacement; spawning the replacement first risks concurrent input-lock (`BlockingIOError`) overlap on the same seat.

### Coordinator cadence, capability routing and dedicated blocker rig

* **One coordinator per 6-client rig on a `90 s` sweep:** wake seats idle over `90 s`, enforce a `<= 10`-action budget per check, enforce a **`<= 3`-action fast `blocked` exit** when required level/ship/unlock/fixture prerequisites are absent, refill queues before reserve drops below 2, and trigger operator context rotation near `~150` steps.
* **Route checks by account capability:** assign UI, options, command-browser, expertise, bazaar, map, GCW status, collections and vendor-catalog checks to fresh low-level accounts; reserve aged/geared accounts for combat, housing, veteran claims, space, crafting and heroic encounters.
* **Slice tickets atomically:** target `2–4` focused checks per ticket rather than open-ended multi-step explorations (which averaged `18–25` checks/ticket in early waves).
* **Dedicate one positioned/geared rig exclusively to blockers:** treat every prior `blocked` report as an unverified claim, diverge across at least five materially distinct hypotheses/rivals (keeping *input/routing/Test Center workaround exists* vs *genuine defect or hard fixture gate*), precommit predictions and stop rules, broadcast every solved workaround fleet-wide, and record confirmed defects/hard gates so other rigs stop retrying them.
* **Final tail-drain work-stealing:** once remaining queues drop to `<= 2`, steal only un-audited pending tail items (`index >= 1`) into idle (`0`-ready) seats so the final tail executes in parallel at `index 0` rather than serializing behind slow stragglers; let seats with no remaining pending work stand down cleanly.
* **Visually verify screenshots before accepting `observed`:** inspect the actual capture before publishing or counting an `observed` claim, catching false-positive text where the expected dialog never opened.

### Verified web client input and HUD recipes

* Pair `aim:x:y` immediately before `click:x:y` to prevent relative pointer drift on the game canvas.
* Open 3D world terminal radials via Target HUD right-click (`right:380:22` at `1024×768`) when 3D mesh raycasts or mouselook intercept clicks.
* For cascading radial submenus, use `aim:X:Y right:X:Y wait:700 aim:SUB_X:SUB_Y wait:400 double:SUB_X:SUB_Y`: a single `click` silently closes the submenu without firing, and keyboard digit keys fire the root radial item rather than the submenu entry.
* To tilt the camera steeply upward without right-drag (for sky, fireworks, or roofline checks), press `Alt` to toggle free-look/mouselook, then `aim:512:120` (`Alt wait:300 aim:512:120`); press `Alt` again afterward to exit free-look mode so subsequent `aim` calls do not keep rotating the camera.
* When chained `aim:x:y right:x:y` overshoots or spins the camera, split `aim` and `right` into two separate action calls so the right-click lands cleanly.
* Never send `text:~` through the browser input harness (it raises an assertion error and clears the last saved action state); recover a stuck cached view with a passive empty-action capture (`[]`).
* Note that Datapad `Teleport (God Mode)` on a cross-planet waypoint keeps the character on the current planet at the target X/Z coordinates rather than switching planets.
* Capture a fresh `wait` frame after `LOGIN` rather than re-reading cached screenshots (which can stay visually stuck on the connecting screen); never press `Escape` on login or character-creation screens.
* Use `v` or `/map` for the Planetary Map (`m` opens overhead radar); confirm `/setgodmode 0` and `/setSpeed 1` before capturing normal-mode proof; use `/showInstanceInformation` to distinguish instance-flagging status from level or travel blockers.
* Press `Alt` alone *first* before opening UI windows (`v` Planet Map, `Escape` Game Menu, `o` Options), and never combine `Alt` and `aim` in the same call; for zero-offset Options clicks, use `Alt` -> `o` -> `aim:X:Y wait:200 click:X:Y`.
* For indoor corridor camera resets, run `aim:512:<y>` followed by a single `PageDown` and `Alt` alone.
* Use `/structureStatus` to open the structure status SUI directly and `/setPermission` to confirm permission syntax without walking to a house sign.
* At the Test Center `Character Builder Terminal` (Blue Frog), acquire a zero-credit normal-mode ship fixture via `Ships -> Pilot Skills -> Freelance - Smuggler Alliance` -> `Ship Chassis -> Factionless YT-2400` -> right-click `3) Generate Ship` to populate a ship control device in Datapad.
* Open a Starport `Ticket Terminal` via `Alt` -> `aim:380:22 wait:300 right:380:22 wait:700` -> `Use` to inspect interplanetary routes and exact one-way fares in normal mode.

### Active fixture staging, normal-mode proof gate and QA server tuning

* **Active fixture resolution instead of starter fast-blocking:** assign one dedicated rig to stage prerequisites on demand — seeding market categories at a local Bazaar, granting profession/level/credit/item/ship fixtures via the `Character Builder Terminal`, pairing a second player for chat/guild/combat checks, and rotating reversible seasonal event profiles — rather than recording repeated blocked results against un-staged starter characters.
* **Strict godmode-for-setup -> normal-mode proof gate:** elevated commands and terminal builders may be used *only* to prepare prerequisites. Every verification sequence must execute `/setgodmode 0` before performing the actual test steps and capturing screenshot proof. `web-fleet fixtures` enforces this handoff via `NormalModeProofPlan`.
* **QA server configuration defaults:** set `idleLogoutTimeSec=86400` (prevent idle disconnects during sustained multi-rig runs), `maxAuctionsPerPlayer=250` (allow seeding all Bazaar categories from a single fixture character), and `manufactureTimeOverride=1` (fast factory runs for crafting checks), keeping seasonal toggles in named reversible profiles so event-specific tests can be switched cleanly across restarts.
* **Multi-rig relaunch preflight:** after stopping headless rigs, inspect each rig's `seats/` directory for stale `up.json` markers, orphaned `.in`, `.working` or `.tmp` queue files, and stale per-seat `manual-input.lock` files (`python3 swg-tests.py web-fleet fixtures --check-rigs <dir...>`) before starting the next launch.

### Eliminate tool-wait ping-pong, separate Tier-1/Tier-2 queues, and automate two-tier recycling

Profiling a live 42-client campaign (7 rigs, all seats active, `~42` screenshots/min) exposed why fast models can still stall near `13–20` resolved tickets/hr instead of `120+`/hr:

* **Inference was not the bottleneck.** Fast operator models averaged **`1.3–2.8 s/turn`** (**`14–23%`** of wall time). The other **`77–86%`** was tool wait time (`8–15 s` per harness call plus `4–8 s` per screenshot read).
* **Uncapped single-action ping-pong multiplied cost.** Individual passes ran **`7–14 min`** with **`17–29` harness calls** and **`8–21` screenshot reads** (averaging **`~200` screenshots per resolved ticket**), plus **`3–4` wasted cold-start turns** per ticket inspecting CLI help/syntax.
* **Mixed queues blocked easy wins.** Multi-step gameplay slogs (multi-tick combat loops, guild/PvP rules, fishing, calibration) sat ahead of 1-pass item, UI, tooltip and slash-command checks.

Apply this four-part architecture to keep sustained velocity high without sacrificing normal-mode proof quality:

1. **Bake harness syntax into operator instructions and cap every batch:** include exact command/coordinate syntax, `/target` + `/conversationStart` NPC shortcuts, and the waypoint warp sequence directly in the operator prompt. Enforce **`<= 5` harness calls** and **`<= 3` image reads** per batch (`low` resolution for navigation, `medium` for final proof), chaining intermediate commands with short delays (`@200`) and keeping `@600` for the proof frame.
2. **Segregate Tier-1 fast batches from Tier-2 gameplay:** partition the backlog with `web-fleet velocity --partition` so fast-lane rigs (`6` of `7` rigs) receive cohesive **`4`-ticket same-screen Tier-1 clusters** (static items/schematics, UI/expertise/tooltips/slash commands, single-NPC/vendor checks) while a dedicated specialist rig handles Tier-2 multi-step gameplay (`0` Tier-2 leaks into fast clusters). Apply a **hard 2-pass kill switch** that moves unproven tickets to a deferred tail rather than sinking `10–20` passes into one ticket.
3. **Reuse persistent per-seat operators and recycle on two tiers:** keep one operator session per seat for consecutive batches, and enforce automatic kill-before-spawn recycling before context bloat slows turns:
   * **Operators:** recycle after **`5` completed batches**, **`>= 35` steps**, **`>= 35k` tokens**, or **`> 3 min` stall**.
   * **Coordinators:** run a **`15`-minute watchdog** that recycles any coordinator at **`>= 15` resolved tickets**, **`>= 160` steps**, **`>= 80k` max tokens**, **`> 6 min` stall**, or explicit `READY_FOR_RECYCLE` signal.
4. **Monitor bottlenecks offline with `web-fleet velocity`:**
   ```sh
   python3 swg-tests.py web-fleet velocity --policy
   python3 swg-tests.py web-fleet velocity --check-recycle sessions.json --role operator
   python3 swg-tests.py web-fleet velocity --partition backlog.json --rigs a,b,c,d,e,f,g --tier2-rigs b --deferred deferred.jsonl
   python3 swg-tests.py web-fleet velocity --profile passes.json
   ```

### Multi-rig relaunch hygiene and guard resilience

* **Retry atomic status-file reads on copy-on-write filesystems:** when multiple concurrent rigs poll a shared `health.json` updated via atomic rename (e.g., on btrfs), retry reads multiple times on `st_nlink == 0` with fresh stats instead of tripping false safety exits.
* **Verify per-seat lock files before relaunch:** `web-fleet fixtures --check-rigs <dir...>` now flags non-empty `seats/<seat>/manual-input.lock` files whose latest entry is malformed, carries `"open": true`, lacks a matching `.in.done` / `.in.out` receipt, or recorded an `"error"` in `.in.out` — back up and clear flagged locks before starting fresh controllers.
* **Retry ephemeral port binds and sequence tab startup:** retry loopback gateway startup (up to 3 attempts) when ephemeral outbound ports collide with rig port ranges, and open all browser tabs before issuing world-entry input.
* **Avoid shared FIFO queue starvation:** do not serialize browser rigs behind unrelated heavy jobs in a shared FIFO queue when the GPU/VRAM/thermal/RAM safety guard is healthy; launch directly under per-rig admission units while keeping all hardware and safety-guard checks intact.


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

### Measure logout delays

One recorded drain took 420.215 seconds to reach the last verified roster. Nine submissions, including their checks, took 57.006 seconds. Their return waits took 363.209 seconds. A tenth actor stayed on hold. Measure the waits separately when evaluating a change to logout scheduling.

Add `--drain timing.json` to the activity command, or pass `drain=Path("timing.json")` to `read_activity`. The optional JSON object contains exactly five fields.

| Field | Required evidence |
| --- | --- |
| `schema` | `swg-drain-v1` |
| `run`, `sha256` | Same run and build as the activity recording |
| `activity_sha256` | Lowercase SHA-256 of the exact activity file bytes |
| `exits` | One row per actor in activity order, including holds |

Use the same millisecond clock and at most 1 MiB. An example row is `{"actor":1,"start_ms":2500,"stop_ms":7000,"result":"returned","background":[[3500,4000]]}`. Start when handling this exit after the actor’s last job. Activity `logout_ms` records actual submission. Stop on the actor’s verified roster (`returned`, matching `roster_ms`), an explicit post-submission deadline (`timeout`) or a safety stop (`held`). Only a hold can lack a submission. Record each observed interval off the selected view between submission and stop as an ordered, nonoverlapping half-open pair. Use an empty list when unobserved.

The `drain` report gives counts and summed milliseconds. `submit` covers handling through submission. `returned`, `timeout` and `held` cover the remaining wait, or all handling for an unsubmitted hold. `background` counts observed windows on verified returns. `submit_overlap_ms` counts simultaneous submission and background return time once per surface, shrinking both intervals by the clock uncertainty at each end. Compare `elapsed_ms` from first start to last stop across equivalent runs to measure wall time saved. Overlap alone cannot establish savings.

`clean_close` covers stop to clean closure. `unloaded` requires two independent post-closure absence sweeps and measures closure to the second sweep. `unverified_unloads` counts missing confirmations. These timings cannot repair a failed return, qualify gameplay or authorize input.

### Compare individual and group readiness

To compare individual server sightings with full groups, add `--readiness readings.json` to the activity command. A trusted adapter exports a separate JSON object with exactly these fields.

| Field | Required evidence |
| --- | --- |
| `schema` | `swg-readiness-v1` |
| `run`, `sha256` | The same run nonce and build digest as the activity recording |
| `activity_sha256` | Lowercase SHA-256 of the exact activity file bytes |
| `ticks` | Up to 4,096 server samples, for example `[{"process":1,"game":31,"window":[1200,1210],"actors":[1]},{"process":1,"game":32,"window":[1500,1510],"actors":[1,2]}]` |

Keep the file under 8 MiB. Use the activity clock in milliseconds. Each sample covers one direct server read with a positive, increasing game tick and a nonoverlapping window on that process (1–128). Include only verified actor numbers after their ready handoff and before logout or closure. Keep each actor on one authority. Use the original activity assignments, including held actors.

Each input surface forms one group. If actors 1 and 2 share their surface, the example gives them leads of 300 ms and 0 ms. `lead_ms` compares the end of the first direct observation to the end of the first single read containing every actor on the surface. Separate reads never combine. Incomplete groups keep null leads. Median and maximum cover all `timed_actors`, including zero leads. `earlier_actors` counts only leads greater than twice the clock uncertainty.

Use `first_issue_ms` for dispatch and `first_progress_ms` for the first advancing pair in a verified command receipt. `return_held` indicates a missing roster return. Check cleanup separately. Early sightings provide a timing comparison only. They grant no input permission, demonstrate no continuous presence and leave all activity outcomes unchanged.

Under the [review workflow](TICKET-WORKFLOW.md), publish the complete, reviewed implementation after focused checks, verify the remote commit, link it in Jira and report the actual game coverage. Keep the ticket **In Progress** and add later evidence against the verified revision.
### Read a capacity bar across several rows

On a first-open regression check, the same character showed 0% (1/250) before and after a layout fix. Integer division truncates the percentage. Both labels were correct. The earlier build showed no fill in three samples. Two clients on the corrected build each showed one yellow column in three initial samples. The second kept it after a tab cycle.

* Preserve the earliest capture and two later frames with advancing render and draw counters. Record delays from the submitted command. An initial capture hundreds of milliseconds later can establish what was visible on first open. A claim about the first presented frame needs a presentation trace.
* Keep the native canvas, displayed viewport and screenshot dimensions separate. Record the label, inner trough, heading and tab landmarks in original screenshot coordinates. A translucent outside edge moved by one classified pixel with changing scene colors while the track stayed fixed.
* Inspect the full stroke. The single yellow column crossed two four-row bands with a gap through the center. A center-only check missed it. Confirm the same column independently with a second color threshold. Keep ambiguous results open.
* Check the return to a clean HUD. Test the quota boundary and persistence separately. A correct label and fill cannot establish what the server accepts.
