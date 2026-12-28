# Named worker assignments on one persistent SWG service

W1 manages requests, approvals, resource availability, assignments, evidence review and delivery. W2, W3, W7 and W8 are the initial testers. W1 verifies their actual availability, assigns distinct compatible cases together, sends each person the exact ID and attempt and asks for a result. Each tester accepts only their own assignment, performs the approved procedure and reports independently. W1 fills each released slot immediately and sends the reviewed result to the requesting ticket worker. No tester selects unassigned work. A tester cannot take their own request.

## New disposable tests

Use [the fresh operator](DISPOSABLE.md) for the supported disposable cases.
Keep the original case and previous evidence. Retired characters and paused
historical custody retain their own state without consuming live client capacity.
A case that needs a particular item or player still uses its original custody.
Only real conflicts and the actual service transition block compatible work.

## Local setup

Use a single trusted local macOS filesystem, Python 3.10+ and the same Studio revision. Keep all board clients on that host. SQLite serializes short transitions with BEGIN IMMEDIATE. The file system contains sanitized evidence. The database is bound to its original path and inode. Never copy or reinitialize a live board. This is cooperative local access control. A shared OS account does not provide adversarial isolation between users. A workflow key proves possession for a board role. It grants no game, VM or desktop rights. Worker evidence still requires human review.

Each user sets their own environment. Use an existing private key for subsequent sessions. Create one only on initial enrollment. Keep all private files outside the checkout and board. The local rehearsal creates a temporary synthetic board with no client or service access.

```sh
export SWG_PULL_BOARD=/absolute/local/board
export SWG_PULL_ACTOR=W2
PRIVATE="$(mktemp -d)"
export SWG_PULL_KEY_FILE="$PRIVATE/queue.key"
pull() { python3 swg-tests.py pull "$@"; }
pull rehearsal
pull key --out "$SWG_PULL_KEY_FILE"
```

Send W1 only the printed fingerprint and role through the existing board channel. Use a 0700 parent and 0600 key. Keep a private record of the location. W1 generates a separate manager key and initializes once after reviewing the legacy inventory.

```sh
pull preview
pull init --expect "$MANIFEST"
pull status
pull pin --path approvals/W2.md
pull authorize --file "$PRIVATE/member.json"
pull configure --file "$PRIVATE/setup.json"
pull resume --file "$PRIVATE/cutover.json"
```

Preview binds inbox, assignments, results, returns and operating records by digest. A changed inventory requires another preview before init. Import preserves historical files, archives completed records and leaves other cases blocked. Old in-flight work adds a hold. Read the status, check actual pending operations and register any additional hold before opening. Resolve imported operations through the legacy proof path below. No historic GO is a new permission. Each pin is exactly the object printed by `pull pin --path RELATIVE`, including path and lowercase SHA-256. Use immutable board files.

The following examples are separate JSON files. Replace placeholders with actual reviewed values. Do not grant all possible capabilities for convenience. A requester has empty capabilities, slots and surfaces and null authorization. A tester requires an immutable authorization pin in results/ or approvals/. Additional testers require explicit authorization in approvals/. Do not rotate a held worker's registration.

```json
{"actor":"W2","fingerprint":"KEY_SHA256","capabilities":["preflight","startup","health"],"slots":[],"surfaces":[],"authorization":{"path":"approvals/W2.md","sha256":"APPROVAL_SHA256"}}
```

```json
{"realm":"swg","endpoint":"127.0.0.1:44453","build":"EXECUTABLE_SHA256","setup":"CONFIG_SHA256","scenes":["tatooine"],"slots":{},"surfaces":{}}
```

```json
{"manifest":"INIT_MANIFEST","no_untracked_operations":true,"record":{"path":"approvals/cutover.md","sha256":"RECONCILIATION_SHA256"}}
```

Start with no slots for service or analysis. For client work, W1 can pause with a recorded reason, configure after draining live claims and resume using the reconciled manifest and record. Keep the five service fields unchanged. W1 may change the registered build, setup or active scenes only through reviewed maintenance. Configure up to ten distinct dedicated client aliases, normally four. Use only verified profiles. For example, an entry in slots can be `"alpha":{"actor":"ordinaryA","account":"localA","roles":["actor","owner"],"profile":"PROFILE_SHA256"}`. Use unique opaque aliases. Node requires the digest returned by `swg_test_studio.pull_board.fingerprint` on the exact parsed private profile. Never submit profiles, login material or private actor IDs. Use a surface map like `{"wineA":"macInput","wineB":"macInput","isolated":"separateDesktop"}`. Share an input alias whenever the input devices or focus can interfere.

## Add an independent slot to an operating queue

Use the full release with `pull extend`. W1 can add an existing, verified, dedicated ordinary profile on a separate slot even while a GUI claim is quarantined. This does not create an account, log in, authorize tests or change a resource held by a worker. The same server, generation, setup, epoch and ongoing claims remain in force. A real world reservation excludes extension. General replacement with configure still requires a pause and a drained live queue.

1. W1 checks `pull roster`, verifies the existing actors, accounts and independent enrollment provenance privately and records the disjointness determination. Only W1 can extend. The ten-slot maximum includes current and quarantined aliases. Use the actual eligible roles only.
2. For a previously bound original slot, reuse the original profile digest and `original738` proof below. For another dedicated slot, W1 assigns an idle authorized tester to supply an opaque receipt. Under `pull authorize`, retain the tester's registered fingerprint, include the approved alias in slots and add the `slot_proof` capability with a reviewed authorization pin. The tester uses only their own private directory and key and runs `pull slot-proof --slot beta --directory "$PRIVATE"`. Return only the opaque slot, proof and profile fields. This reads one private profile and makes no connection. Keep raw profile data off the board. A scoped profile receipt expires on a generation or epoch change.
3. W1 copies the exact epoch, generation and roster digest from the current `pull roster` output, omits registered, attaches the immutable enrollment source pin and confirms disjointness with every existing alias and account. This human comparison is essential for historical aliases without comparable profile or actor fingerprints. Replace all placeholders with verified data. Use the returned proof digest for other profiles. The string `original738` is restricted to the original authenticated SWG-738 slot and profile.

```json
{
  "epoch": 2, "generation": "CURRENT_GENERATION", "roster": "CURRENT_ROSTER_SHA256",
  "source": {"path": "results/enrollment.md", "sha256": "EVIDENCE_SHA256"},
  "disjoint": true,
  "add": {"alpha": {"profile": "PRIOR_PROFILE_SHA256", "proof": "original738", "roles": ["actor", "fresh"]}}
}
```

4. W1 runs `pull extend --file "$PRIVATE/add.json"`, then `pull roster`, `pull idle` and `pull why`. On a stale digest, review the new roster and all declared prerequisites again. Existing aliases cannot be overwritten. New profile receipts compare exact profiles and distinct account and character fingerprints. W1 must separately verify eligibility and authorize specific roles for the actual procedure. Admission still requires current service health. Compatible jobs can overlap. The affected actor, account, item, GUI, input and tester remain held until verified release. No new world change can cross this hold.

### What counts as a test result

Judge only the fix and expected behavior in the request. Ordinary setup, logout and reconnect belong to the tester's work. Reconnect within the same assignment when needed without repeating completed actions or granting an item twice. Do not add persistence checks unless the ticket explicitly calls for them. Preserve real active sessions, explicit holds and actual outstanding changes. A missing log alone never reserves a resource.
## Intake, matching and named dispatch

The ticket owner writes one scoped inbox/REQUESTER-case.md. Include scope, exact prerequisites, success criteria, exclusions, data restoration, requested evidence, authority and any required two-player interaction. The requester or W1 registers a new ID with the current file digest. For migrated IDs inspect the existing record instead. W1 pins the reviewed worker procedure under procedures/, then readies the blocked record at its current version.

```sh
pull pin --path "inbox/$ID.md"
pull request --id "$ID" --expect "$REQUEST_SHA256"
pull show --id "$ID"
pull ready --id "$ID" --expect "$VERSION" --file "$PRIVATE/plan.json"
pull idle
pull why
pull assign --file "$PRIVATE/wave.json"
```

Plan example for a zero-client read-only preflight follows. Use an actual future expiry in integer Unix seconds. A readiness decision never widens the underlying authority.

```json
{"kind":"preflight","setup":"CONFIG_SHA256","procedure":{"path":"procedures/inputs.md","sha256":"PROCEDURE_SHA256"},"roles":{},"requires":[],"resources":["caseOutput"],"surface":null,"world":false,"depends":[],"expires":0,"node":null}
```

Choose a compatible set from idle testers and ready versions. A wave can have one entry. A stale version, occupied resource, duplicate assignment, expired plan or wrong role rejects the whole wave. Resolve the conflicting entry and dispatch the remaining eligible entries immediately. Read `why` for specific conflicts including input surface, role, slot, shared resource, self-assignment and dependencies. Scopes in requires are additional worker capabilities. Dependencies are case IDs with a reviewed pass. Reserve shared mutable fixtures, file writers and artifact consumers using identical resource aliases. Immutable independent reads need no broad world exclusion.

```json
{"W3":{"id":"W7-636-city-banners","version":2},"W7":{"id":"W4-1017-radar-pair","version":2}}
```

W1 sends each named tester the actual attempt, ID, exact procedure and instruction to perform it and report back. The CLI does not send chat messages. Before resending a missed message, check `idle` and `show`. Resend the same unaccepted attempt. Only unaccepted offers can expire safely or be withdrawn with `pull withdraw --id "$ID" --attempt "$TOKEN" --reason "$REASON"`. Accepted or started work remains held on expiration, loss of contact or clock reversal.

The named tester uses their own credentials. Read each successful response before proceeding. Set TOKEN from the assignment, never from a different attempt. Keep a heartbeat at intervals well below 900 seconds. Abandon on a safety issue. Never operate on a refused or expired claim.

```sh
pull claim --id "$ID" --attempt "$TOKEN"
pull start --id "$ID" --attempt "$TOKEN"
pull heartbeat --id "$ID" --attempt "$TOKEN"
```

## The shared server

Use one existing isolated service on the local loopback endpoint. No per-job launch, shutdown, VM, clone, additional instance, speculative scene activation or event toggle. The shared workflow disables automatic desktop and independent runtime commands. Ordinary standalone Studio runs outside this workflow retain their usual protections.

* **Startup** uses the one Controller-shared-realm request. Use kind startup, world true, empty roles and null surface. One named worker inspects the expected pre-existing instance, baseline, active authorities, competing sessions and leases, dependencies and current state. No gameplay. In the existing operational handover, identify the approved existing service by its stable private identity, persisted mount and effective executable, class, guard and configuration hashes. Stop on transitional state, conflicting activity, missing dependency or wrong baseline.
* **Inspection** uses a pin to evidence/ATTEMPT/before.json in `pull inspect-service --id "$ID" --attempt "$TOKEN" --file "$PRIVATE/before-ref.json"`. Include id, tester, attempt, observed (integer Unix timestamp), instance (stable instance digest), realm, endpoint, build, setup and scenes as top-level fields. Supply state stopped or healthy plus verified booleans original_instance, local_only, baseline_verified, no_conflicts and dependencies_ready. A healthy instance requires the verified generation. No made-up values.
* **Execution** occurs only after the protected decision. On adopt, leave the healthy service unmodified. Only start-existing-once permits the named tester to recheck and invoke the existing approved launcher on that exact stopped service once. No automatic retries or dependency changes. Studio never executes commands embedded in a request. Leave the same service up while idle.
* **Readiness** requires a new evidence JSON including the same identification and baseline fields, actual observed time, started_utc, generation and independently verified login_healthy, game_healthy, endpoint_healthy and left_running. Include starts equal to 0 for adoption or 1 for startup. Derive generation using `fingerprint([instance, started_utc])` from pull_board, keeping exact timestamp precision. Include corroborating process, scene, local socket, artifact and guard evidence. A passing worker submission needs W1 collection before client admission.
* **Renewal** is a named, zero-client read-only health case. Use kind health, current generation, world false, no surface and no slots. Check the same instance and start time. Return fresh readiness evidence. Use a collected health case again only with a new scoped renewal record. Observations expire in 900 seconds. There is no background service monitor. Expiry blocks gameplay admission and never stops or restarts the service.
* **Standalone maintenance** uses an authorized case, kind maintenance, world true, no slots, current generation, designated tester, approval pin in approvals/, rollback pin in procedures/ and target containing exactly realm, endpoint, build, setup and scenes. Drain affected live work. Independent offline checks may continue. Inspect the healthy prior generation with verified drained and rollback_verified. Only approved-maintenance permits the named worker to perform that scoped operation. Verify the target, actual timestamp and readiness. Include verified_target and rollback_available. On a verified rollback use partial with original_configuration_restored and rollback_verified and health matching the original baseline. Keep report and release build equal to the starting baseline. W1 accepts the verified service state on collection. Renew stale plans against the current generation. Uncertain state requires quarantine.

## Concurrent clients during a service window

W1 dispatches each ready case as soon as an eligible tester and its actual resources are free. A worker's authority to change the service does not exclude ordinary play while the service is stable. This applies before a planned change and while waiting on a timer. For example, one tester checking a holiday vendor menu and another measuring ship attack speed can use the same scene on different clients if the active build and effects are compatible. Neither needs a broad holiday or scene lock. This example describes scheduling only.

* Use `pull status` for the current realm, build, setup, generation and supported scenes. Plan unrelated play against that accepted setup and generation with world false, the necessary scene subset, the actual role and specific resource aliases. Bind conflicting item, event effect, target, GUI surface and input consistently across plans. Protect the real conflict, including any shared artifact that a job writes. A reader of a shared stable setup need not reserve its configuration.
* Use `pull idle`, `pull why` and `pull assign` for one eligible worker or several together. Report concrete conflicts and refill independently. Each worker follows the normal claim, start, refresh and ticket procedure. Use the same installed code across supervisors. Separate protocol and Node processes on the same board share a lease only on the accepted service, generation and driver revision with distinct identities and resources. Ordinary reports use the active build. The worker with change authority keeps the original rollback baseline.
* When a physical transition becomes necessary, coordinate only the active sessions and reservations affected by that change. A restart affects every connected client of the one service. Check `status.change_blockers` by window ID. Allow active clients to exit normally and coordinate unstarted offers with W1. Never interrupt an active client. Offline work can continue. The ordinary assignment and `begin-change` transactions exclude one another. The first overlapping assignment also installs a local SQLite trigger that refuses a stale CLI's change over reserved clients. A refusal does not authorize a change.
* Once authorized, stop new admissions during the actual transition through W1's acceptance of the effective build with `review-change`. Continue normal compatible assignments on that generation. Renew only plans that became stale. Standalone maintenance and incompatible world changes still require exclusivity.

## Returning to the same assignment after a restart

Each tester reports whether a restart is needed, the reason and exact step, updating W1 when that changes. W1 notifies all four testers before the actual stop, coordinates affected live sessions and sends the return notice to all four as soon as the same server accepts play. The CLI records reservations and steps. W1 sends the messages, including each affected worker's next step. There is no wait for idle responses. Continue offline preparations during the outage.

1. Finish a completed test normally. For an unfinished ordinary assignment, reach a safe boundary, disconnect the allocated clients and settle changes. Do not split a single-session action or interrupt a driver. Leave existing evidence intact. The transition owner retains the normal service procedure.
2. The named worker on a running ordinary job records the actual generation from the assignment and the current steps in a private file. An example follows.

```json
{"generation":"CURRENT_DIGEST","last":"Recorded menu contents","next":"Check the quoted price","disconnected":true,"changes_pending":false}
```

```sh
pull checkpoint --id "$ID" --attempt "$TOKEN" --file "$PRIVATE/step.json"
pull status
```

3. The job appears in `parked`. This preserves the exact tester, attempt, previous evidence, actor and resource locks without an active session or heartbeat. W1 sees affected assignments under `change_blockers`. Do not pause the entire board. Allow normal work until the actual transition. Existing driver, scene, account, input and item conflicts still apply.
4. Once the designated worker returns the service to play, W1 records the normal `review-change` for that generation or collects the standalone maintenance result. W1 notifies all four immediately and directs affected workers to continue. Do not wait for the operator's case, an unrelated test, a future restart or a timer. Each worker uses their normal fresh service observation for the new build and generation, under the same attempt.

```sh
pull refresh --id "$ID" --attempt "$TOKEN" --file "$PRIVATE/health-ref.json"
pull show --id "$ID"
```

5. A valid refresh returns the assignment to running in the same transaction. Read the last checkpoints entry and resume at next. Resume normal heartbeats. No second assignment, start or replay. Missing required scenes or incompatible builds affect only the work that depends on them. No checkpoint permits a second invocation of a spent single-use action. Report actual limitations using ordinary finish. Keep all cooperating clients on the current CLI for these commands.

## Live test types

Set generation to the accepted digest and scenes to the required supported subset. Each tester holds one test. Use a single role by default, for example `"roles":{"pilot":["alpha"]}`. A required interaction needs exactly two distinct playing clients atomically bound and released. Include both interaction and necessity in the plan, verbatim from the request or approved amendment. Explain the interaction and why one player or sequential steps cannot prove it. No passive witnesses, duplicate pairs or capacity trials. Independent compatible tests can overlap.

After start verify the actual target and submit a fresh health pin with `pull refresh --id "$ID" --attempt "$TOKEN" --file "$PRIVATE/health-ref.json"` before login. Repeat with fresh evidence during long checks. Heartbeats do not refresh health. Never log into a different instance or run a case on an incompatible server. If the service changed, report `pull fault --id "$ID" --attempt "$TOKEN" --reason "$DETAIL"`, stop and notify W1.

| Kind | Worker procedure |
|---|---|
| offline / preflight | Read only the approved immutable inputs. No actors, service changes, input or GUI. |
| manual / protocol | Use the exact scoped procedure with one approved dedicated actor or a documented interacting pair. Manual operator checks require real observations. |
| gui | Reserve the actual surface and input, client files, pilot and hull. Use the approved isolated launcher. Confirm window identity, executable and precedence. Capture only the approved game window, record visible assertions and restore client settings, files, HUD and input. Wine input remains manual. |
| node | Pin one exact run, explicitly bound client slots and all declared resource aliases. Verify private profile and fixture hashes. Run Studio's local Node supervisor as the named tester. |

**SWG-1056 / SWG-1185** uses a single playing role. Use world true for the approved global replay. Use `"roles":{"actor":["operatorB"]},"sequence":["operatorB","observerA"]` with both actors protected. B must be ordinary before each authorized command and restored and verified immediately after it, even on failure. A stays non-GM. No other actors, commands or privilege changes. After each complete logout and restoration submit a fresh pinned JSON containing id, attempt, tester, current bindings, zero-based step, verified_logout true and restored true using `pull switch --id "$ID" --attempt "$TOKEN" --file "$PRIVATE/switch-ref.json"`. Verify the newly returned single binding. Refresh with a new observation containing its distinct step before the next login. Keep independent evidence for every transition. No activation from a registry or rollback preflight.

**SWG-1017 / SWG-1018** uses one eligible Windows pilot under kind gui. Confirm the approved formatter and layout have precedence, preserve backups and check visible range, altitude and clearance at the required sizes on the authorized route. A file review cannot establish a rendered result. No combat inferred. **SWG-738** uses [view738](SWG738.md#single-session-node-observation) for the newly issued item. Use bandolier_fresh only for a separately approved preexisting ID. Verify independent creation and removal authority for the disposable item, direct custody, bag space, actual loaded table and zero children. A raw 0/50 attribute alone is insufficient. No implicit grants, deletion or transfer.

**Node** requires an explicit pin in node for one job. Include fixtures as the SHA-256 of approved private fixture bytes for gameplay or actions. An optional admission pin allows one exact preliminary admission for the same roster. Each invocation needs its own private permit and the same started assignment. Refresh health again between admission and the authorized action. A previous service generation cannot supply a valid admission. Follow the [Node setup](README.md#local-parity-node-checks-on-macos) and [typed evidence procedure](ACTION_TESTS.md).

```sh
export SWG_PULL_ID="$ID" SWG_PULL_ATTEMPT="$TOKEN"
python3 swg-tests.py plan-node --file "$PLAN" --permit "$PRIVATE/permit.json"
python3 swg-tests.py --workspace "$PRIVATE/attempts" run-node --file "$PLAN" --permit "$PRIVATE/permit.json"
```

Use distinct private workspaces and settings. Each supervisor joins a common durable lease only under the same board, service generation, setup and driver revision. The membership check protects private account, actor and fixture identity in addition to queue aliases. A short file gate serializes membership updates. Separate processes may run concurrently. A bad release retains that member without freeing its claims. Never delete the canonical directory or sibling gate to bypass an existing owner.

## Ordinary inspection on an existing protocol claim

Two explicit procedures can use a read-only adapter without converting the reservation, reassigning the profile or creating a second session. The authenticated named tester uses their existing `kind: protocol` claim, on the same server, with one verified slot, no GUI, no world change and no Node manifest. No other case can use this entry point.

| Existing request | Slot | Read-only scope |
|---|---|---|
| W7-636-city-banners | beta | Own citizenship and place_streetlamp baseline, direct inventory and banner templates. Only independently verified safe banners can have their menu requested. |
| W3-185-redeed | gamma | Own inventory, datapad, YT-2400 device, contained hull and deed templates. A unique nearby Test Center character builder can have its menu requested. |

Use the existing tester key, actor, board, assigned case ID and attempt. Verify accepted, started and refreshed state on the single current generation. Keep the heartbeat current. Never repeat the command for a spent attempt. Resolve the directory through the authorized private operator handoff, with tracing off. The profile must match the previously attested digest. Do not read, copy or display credentials. Use the pinned web client source directory and Node 24.4.0.

```sh
export SWG_PULL_ID="$ID" SWG_PULL_ATTEMPT="$TOKEN"
python3 swg-tests.py pull protocol-observe --id "$ID" --attempt "$TOKEN" \
    --directory "$PRIVATE" --library "$PINNED_LIBRARY"
```

The observer performs ordinary logout and releases its own membership on exit. Report the actual observations and limits. Menu visibility cannot establish placement or grant. An absent local terminal says nothing about the rest of the scene. Unknown fields stay unknown.

Banner menu requests can themselves trigger recovery on a placed item. The default performs no such request. Only if W1 has specifically reserved those exact objects and the holder independently verified unplaced, city_id zero and buildable conditions, provide a private 0600 file named unplaced-ATTEMPT.json before connecting. It must bind id, attempt, slot, generation, profile digest, unplaced true, buildable true, city_id integer zero, independent_proof SHA-256 and items with one or both exact jedi and sith object IDs as decimal strings. No item may be selected by template alone. The observer rechecks direct custody in the same actor inventory and exact template before requesting type 111 availability. It never selects any menu entry. No terminal grant, inventory alteration, world change, chat or movement is supported.

The bounded receive decoder uses [the server package declarations](https://github.com/SWG-Source/src/blob/d0cd99e0bc4aa20a61247ac2db37caf164557557/engine/server/library/codegen/package_data.txt), [baseline identifiers](https://github.com/SWG-Source/src/blob/d0cd99e0bc4aa20a61247ac2db37caf164557557/engine/shared/library/sharedNetworkMessages/src/shared/common/BaselinesMessage.h) and [map packing](https://github.com/SWG-Source/src/blob/d0cd99e0bc4aa20a61247ac2db37caf164557557/external/ours/library/archive/src/shared/AutoDeltaMap.h#L350-L363). Only the selected actor’s owner command map and directly attached player record contribute to the public assessment. No city name, actor identity, raw packet or chat text is included.

### SWG-185 terminal inspection on gamma

Use the explicit terminal command for the authorized owner interaction only. W1 reserves shipTerminal185 on the W3-185-redeed protocol plan with the single registered gamma profile on Tatooine, world false. Use a single login. A prior spent attempt cannot run again. Neither this command nor an ordinary menu check requires a server restart.

```sh
set +x
export SWG_PULL_ID="$ID" SWG_PULL_ATTEMPT="$TOKEN"
python3 swg-tests.py pull protocol-terminal --id "$ID" --attempt "$TOKEN" \
  --directory "$PROFILE_DIR" --library "$WEB_CLIENT"
```

The direct datapad slot and the owner's packed equipment are checked against the exact template. See [the packed object format](https://github.com/SWG-Source/src/blob/d0cd99e0bc4aa20a61247ac2db37caf164557557/engine/shared/library/sharedGame/src/shared/core/WearableEntry.cpp#L83-L113). A changed or missing packed slot cannot establish current ownership. Record datapad_source, the visible child count and device or deed menus. Only the exact owned YT-2400 device and non-reward deed can be queried for Pack or Create Vehicle. Neither action is selected.

The command counts visible and reachable builder terminals. It requires one reachable in the same coordinate frame within the client's six-metre use limit, with enabled server-notified Use. It recognizes only the matching Test Center Terminal list, Ships and Ship Chassis. On the final list it records the exact Factionless YT-2400 listing and can send only Cancel. Record chassis.pages, yt2400 and cancel_sent. An unavailable page, absent local terminal or unresolved datapad is a limitation. Cancellation sent does not imply server acknowledgement. The adapter cannot move, accept a grant, convert, equip, trade or delete items. Submit the observations with ordinary logout and exit.

For SWG-636 the ordinary static-item handler writes a character flag even if issuance fails. A later item deletion cannot undo this write. Leave the builder untouched. The separate [one-banner procedure](#swg-636-and-swg-518-outside-city-nonmayor-control) uses only the approved temporary helper. A noncitizen baseline alone does not prove presence in the correct isolated test city. Do not repeat a baseline to substitute for the nonmayor interaction.

## Submission and next phase

After leaving the client and completing any changes the tester submits a report with exactly id, attempt, tester, bindings, build from the original job baseline, outcome, summary, limits and evidence. Use a pin to the sanitized ticket result in evidence/ATTEMPT/. Outcomes are pass, partial, fail or blocked. Identify the exact expectation and any remaining gap. No separate cleanup record, save receipt or post-save unload is required. Older reports remain readable. If an actual session or mutation remains outstanding, keep ownership and handle that issue before finishing. Do not convert it into a failed ticket assertion.
```sh
pull finish --id "$ID" --attempt "$TOKEN" --file "$PRIVATE/report.json"
pull show --id "$ID"
pull collect --id "$ID" --expect "$REPORT_SHA256" --reason "$REVIEW"
pull show --id "$ID"
```

The tester runs finish. W1 reviews the submitted record and collects once. **Collection completes that phase.** W1 communicates the result and limitations to the original requester and can immediately advance eligible work. No requester response is needed for completion, dependencies, assignment or advancement. The addressed return stays on file. For the current collected result, W1 or its requester can use `pull deliver --id "$ID"` to reprint delivery details. Only the original requester can optionally record receipt using `pull ack --id "$ID" --expect "$RECEIPT"`. No other role acts on their behalf.

Both collected and previously acknowledged records work as they stand. Do not collect again or change older records. Use the current version from show. If a real optional receipt changed the version, inspect the current record before proceeding. The next phase retains the original report, digest, review and actual prior status in history. A clean worker submission frees its resources before delivery. W1 immediately reviews idle and why and dispatches other eligible work.

Advance a collected preflight, health renewal or unresolved partial, blocked or aborted case only on newly reviewed evidence. Preserve the ID and original return. W1 pins an immutable JSON file in approvals/ with exactly id, requester, prior_attempt, report_sha256, scope and authority. Identify the new evidence and unmet scope. Invoke `pull advance --id "$ID" --expect "$VERSION" --file "$PRIVATE/change-ref.json" --reason "$REASON"`. Ready that new blocked version with a fresh procedure. The queue records authenticated actions and digests. These are local role attestations, not external digital signatures.

## Interruption and recovery

* W1 can block a ready case by exact version or pause dispatch with a reason. A tester can abandon a held job with exact ID, attempt and reason. Accepted work with incomplete cleanup, an expired heartbeat or uncertain ownership stays quarantined. Never transfer an active session.
* After the original tester or an authorized idle recovery tester independently verifies cleanup, submit an aborted report with matching allocation and separate release proof using `pull reconcile --id "$ID" --attempt "$TOKEN" --file "$PRIVATE/aborted.json"`. A retained driver membership requires that original supervisor process to be absent. The worker reconciles just that member. W1 independently verifies and uses `pull recover --id "$ID" --attempt "$TOKEN" --expect "$VERSION" --reason "$REVIEW"`, then collects and routes the aborted result. No automatic retry.
* For an external hold W1 uses `pull hold --id "$ID" --file "$PRIVATE/hold.json"` with world, locks and reason. Use exact canonical names like slot:alpha, account:locala, resource:radar or input:macinput. The recovery worker uses `pull hold-proof --id "$ID" --attempt "$NONCE" --file "$PRIVATE/proof-ref.json"`. The pinned evidence JSON must contain id, nonce, tester, released true and observations. W1 verifies and calls `pull unhold --id "$ID" --attempt "$NONCE" --expect "$PROOF_SHA256"`. Never clear an underlying runtime lease by deleting a queue record.

## Continuous protected Endor window

The one original W5-1185-outpost case can advance from a collected preflight to a single held assignment covering staging, the approved replay with exactly one genuine reload, and restoration. No new requester record or reset of an activation. This is available only after verified target, rollback copies, activation authority, readiness and resource eligibility. Preserve existing 740/840-second safeguards and individual ordinary-mode receipts. The CLI does not execute a restart or an event.

Use the sequential plan above, the prior generation, both scene names, a designated worker with maintenance and world plus manual or gui capabilities. Add window with exactly target (the five approved baseline fields for the temporary setup), approval (pin in approvals/), rollback (pin in procedures/) and registry (expected resolved registry SHA-256). Review an exact rollback including prior absences. The worker retains the same assignment and both identity protections throughout. The outpost worker may use its case clients only after W1 accepts staging and before final restoration. Unrelated clients follow the concurrent assignment rules above. No login during a transition. No change to the original report build. Keep heartbeats running while waiting on checks.

Repeat the following protocol for phase stage, then reload, then restore. All pins must be different attempt-local observations. ID, attempt, tester, phase, observed and instance appear in each transition record. Independently verify the actors and ordinary state.

1. Verify zero clients, no conflicting operations, effective current generation and exact rollback. The before observation includes generation, original_instance, local_only, baseline_verified, no_conflicts, dependencies_ready, drained, rollback_verified, actors_ordinary and sessions_closed. Include current bindings and switch_count after staging. The named worker issues `pull begin-change --id "$ID" --attempt "$TOKEN" --file "$BEFORE_PIN"` once. Verify the exact returned action and target. A failed prerequisite permits no mutation. Set rollback_only true in the reload inspection only to skip the replay and go straight to approved recovery.
2. Follow only the scoped maintenance procedure on the original instance. The after observation includes action, previous generation in previous, actual new started_utc and generation, all target fields, local_only, guards_checked and the four health checks. For stage and reload, verify actual registry digest in registry, effective_read and callbacks_checked. Require evidence of the actual loaded registry and effective callback guards. For restore, verify original_configuration_restored, prior_absences_restored and event_clear.
3. Worker uses `pull end-change --id "$ID" --attempt "$TOKEN" --file "$AFTER_PIN"`. W1 reviews the actual evidence and submits `pull review-change --id "$ID" --attempt "$TOKEN" --expect "$AFTER_DIGEST" --reason "$REVIEW"`. A new verified generation is mandatory. The reservation remains held. No automatic service operation. Between changes the worker refreshes against the accepted temporary baseline and performs only the permitted steps with one active binding. Use the normal switch checks between B and A and fresh release evidence before each transition.
4. After W1 accepts final restoration, submit the normal report using the original baseline. Early rollback cannot pass. If nothing started, an explicitly blocked clean report is possible. If interrupted, keep the quarantine. A verified restoration already performed under the approved recovery procedure can be recorded by the original tester using `pull rollback-proof --id "$ID" --attempt "$TOKEN" --file "$RECOVERY_PIN"`. Include phase, original baseline, actual generation and start, identity, inspection, health, drained, rollback_verified, actors_ordinary, sessions_closed, original_configuration_restored, prior_absences_restored, event_clear and guards_checked. Complete the normal reconcile and W1 recover path. This records an existing recovery only. Never replay an uncertain activation.

## Single-item maintenance window

For W3-738-bandolier use the [one-session procedure](SWG738.md#temporary-helper-on-the-same-service). One designated tester keeps ownership from installing the exact temporary class through the normal logout and replacement of the original files. No Endor reload or second player is part of this case.

## Reversible ticket procedures

The original request and its authenticated requester stay the same through preparation and play. After W1 collects setup, keep the existing scope and any explicit holds. Apply the [collection and advance procedure](#submission-and-next-phase) before W1 assigns a later phase. No helper may run from a setup assignment.

For either of the two cases below, use the current original setup and generation with the designated tester, world true, no sequence and node null. The tester needs maintenance and world capabilities plus the capabilities for the actual clients. Pin both approval and rollback under their normal board directories. Hold only the declared resources during stable play. These are two separate temporary changes on one service. A banner change must start from the original class, never a bandolier candidate.

1. After claim and start, perform **stage** using the shared before and after fields and begin-change, end-change and review-change commands described above. Coordinate only the actual transition. Notify all testers before a stop and when the server accepts play. Once W1 accepts the generation, compatible clients can work while this case continues. The designated tester uses refresh before the scoped interaction.
2. Preserve the current attempt through gameplay. A second restart in the future does not reserve clients now. Return only the test changes. Before **restore**, finish the scoped client operations and coordinate actual connected peers. Use the same transition commands, verify a new generation on the original service and leave it running. There is no intervening reload, operator switch or new test assignment.
3. Report against the original baseline and tie actual observations to the staged generation. W1 reviews and returns the result to the original requester. Missing observations remain inconclusive. Keep any actual unresolved changes protected. Do not repeat a spent action.

### SWG-636 and SWG-518 outside-city nonmayor control

**Preparation.** For W7-636-city-banners, W3 can prepare once in its designated preflight with the protected original beta profile, the specific A1851 approval and the stock player source. Keep the private output outside both the repository and board. The source hash and scope identify that one copy. Never repeat an existing preparation.

```sh
pull prepare-636 --id W7-636-city-banners --attempt "$PREPARATION" \
  --directory "$BETA_DIRECTORY" --base "$STOCK_PLAYER" --out "$PRIVATE_BUILD/base_player.java"
```

Compile and compare only within approved isolated tooling. The template keeps the production city handler intact. It uses one disposable item_pgc_jedi_banner in the original actor's direct inventory and a temporary reservation at the unchanged outdoor position. The server rechecks actual city lookup, mayor status, buildability, ordinary state, isolation within 32 metres, Test Center flag and inventory. No move, real city mutation, privilege, menu selection, other item grant or permanent marker is authorized.

**Play.** W3 uses kind protocol, one registered role with only beta, scenes ["tatooine"], surface null and resources banner636, betaSite636 and the same shared player class resource as SWG-738. Window has exactly target, approval, rollback, source and helper. Source and helper are the approved generated source and class SHA-256 values. The target preserves the original five service fields. Supply source and loaded_helper after stage if independently loaded. If the new process loads only on attachment, supply mounted_helper and mount_verified true instead and retain the actual mount evidence. No ordinary protocol-observe invocation or pre-existing banner input is part of this procedure.

Use an empty owned 0700 directory named studio636-SCOPE on both sides, where SCOPE is the preparation scope. Use the approved operator mirror with exact private 0600 bytes, one write per file. Outbound files are arm.permit, issue.permit and remove.permit. Inbound files are arm.used, ready.receipt, issue.used, new-id.receipt, issued.receipt, absent.receipt and any hold. Never infer a receipt from a permit or disclose its raw contents. After refresh, arm and wait for confirmed delivery of the arm permit before the one client connection.

```sh
set +x
ID=W7-636-city-banners
pull arm-636 --id "$ID" --attempt "$TOKEN" --directory "$SPOOL"
# Verify mirror delivery before the next command.
pull protocol-banner --id "$ID" --attempt "$TOKEN" --directory "$BETA_DIRECTORY" \
  --library "$PINNED_CLIENT_LIBRARY" --exchange "$SPOOL"
```

Keep the mirror operating through removal. The supervisor requires actual arm consumption, a fresh server receipt and the matching direct inventory on the same client before issue. The issue marker and returned ID must match. Only that newly observed Jedi banner may receive one radial request. An enabled Inspect and a correlated response without menu type 111 establish the negative observation. Never equate a timeout, invalid response or disabled entry with absence. Capture any offered command as observed without selecting it. The supervisor requests removal even on a missed response. The helper also has a 45-second fallback for the same unchanged item while connected. Require the later authoritative absence, original inventory and space, unchanged site and ordinary exit. A hold or conflicting item state requires preserving the assignment. Never broaden the deletion or issue another item. For restoration verify original_class_restored, original_configuration_restored and temporary_files_removed. This outside-city control cannot prove an in-city, mayor or capacity result.

### SWG-426 Theed duel

For W4-426-theed-strafe, W2 needs kind gui, the registered Windows surface and protocol in requires. Use the two exact interaction and necessity sentences from A1848 in the approved amendment and plan. Bind distinct registered roles to legacy-a for the pilot and legacy-b for the consenting ground opponent. Reserve tieDefender426, groundControl426 and the actual shared pilot and ship aliases. The new plan requires scenes ["naboo"]. The target uses the approved options digest and ordered scenes ["naboo","tatooine"] on the original endpoint, build and realm.

Window contains exactly target, approval, rollback and scene_pins. Use W2's immutable verified scene-pins.json under evidence for the same case. Both before observations include the exact bindings. Include actual scene_inputs with options and launch_guard hashes in each transition observation. They match rollback before stage, proposed after stage and before restore, then rollback after restore. Confirm original_configuration_restored at the end.

The queue binds the clients together. W2 operates the matched Windows client and an independent approved ordinary ground channel. Confirm ordinary eligibility, actual consent, current hull, target, authority, safe nonlethal bound and a normal accepted duel before the one permitted strafe. Correlate pilot frames and movement with the ground observation and actual combat. End the duel, land and pack the ship, restore both actors and exit. If any required condition is unavailable, stop safely and report only observations obtained. No automatic firing, new spawn, grant, settings change, duplicate shot or first-launch repeat.
