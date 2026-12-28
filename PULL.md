# Named worker assignments on one persistent SWG service

W1 manages requests, approvals, resource availability, assignments, evidence review and delivery. W2, W3, W7 and W8 are the initial testers. W1 verifies their actual availability, assigns distinct compatible cases together, sends each person the exact ID and attempt and asks for a result. Each tester accepts only their own assignment, performs the approved procedure and reports independently. W1 fills each released slot immediately and sends the reviewed result to the requesting ticket worker. No tester selects unassigned work. A tester cannot take their own request.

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

### Persistence evidence for prospective sessions

An already authorized local application-message observer can supply evidence independent of optional login logging. On the original GameServer to PlanetServer stream, correlate the exact private actor, authority, client lifetime, generation and attempt. The save request UnloadedPlayerMessage precedes the successful originating UnloadPersistedCharacter broadcast. The same authority forwards PersistedPlayerMessage **after** this broadcast. An independent database response to the game server, if visible, precedes that broadcast. Reject missing, conflicting, forwarded-only, out-of-order, reconnect or transfer evidence. Check actual client, pending and world clearance separately. Preserve the underlying record privately, then provide the independently verified digest as part of the existing confirmation procedure. Neither silence nor process exit establishes persistence.

The application stream's availability needs separate verification on the approved local setup. Studio does not start a listener, alter server settings or acquire rights. Do not collect unrelated traffic. If the approved sources cannot establish completion and subsequent removal, retain the affected resources. No change to the recovery requirements follows from this possible evidence route.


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
{"W2":{"id":"Controller-shared-realm","version":2},"W3":{"id":"W5-1185-outpost","version":2},"W7":{"id":"W4-1017-radar-pair","version":2},"W8":{"id":"W3-738-bandolier","version":2}}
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
* **Renewal** is a named, zero-client read-only health case. Use kind health, current generation, world false, no surface and no slots. Check the same instance and start time. Return fresh readiness evidence and a separate release. Use an acknowledged health case again only with a new scoped renewal record. Observations expire in 900 seconds. There is no background service monitor. Expiry blocks gameplay admission and never stops or restarts the service.
* **Maintenance** requires a separate authorized case, kind maintenance, world true, no slots, current generation, designated tester, approval pin in approvals/, rollback pin in procedures/ and target containing exactly realm, endpoint, build, setup and scenes. Drain affected live work. Independent offline checks may continue. Inspect the healthy prior generation with verified drained and rollback_verified. Only approved-maintenance permits the named worker to perform that scoped operation. Verify the target, actual timestamp and readiness. Include verified_target and rollback_available. On a verified rollback use partial with original_configuration_restored and rollback_verified and health matching the original baseline. Keep report and release build equal to the starting baseline. W1 accepts the verified service state on collection. Renew stale plans against the current generation. Uncertain state requires quarantine.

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

**Node** requires an explicit pin in node for one job. Include fixtures as the SHA-256 of approved private fixture bytes for gameplay or actions. An optional admission pin allows one exact preliminary admission for the same roster. Each invocation needs its own private permit, independent release confirmation and the very same started assignment. Refresh health again between admission and the authorized action. A previous service generation cannot supply a valid admission. Follow the [Node setup](README.md#local-parity-node-checks-on-macos) and [typed evidence procedure](ACTION_TESTS.md).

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

If independent persistence evidence is unavailable for this approved ordinary observation, add `--unverified-hold` to that **one** command. It performs the read-only observation, verifies ordinary client exit and leaves a durable hold on uncertain resources. Give W1 the measured partial result and the exact missing evidence. This is never a verified release. Do not reconnect or delete the membership directory. Only the normal reconciliation procedure can restore the allocation.

Without that flag, the worker can independently attest the observed save and removal after receiving verify_save_and_unload. Use a separate shell with the same role, board and assignment variables. Substitute OPERATION from the observation output. Do not submit an unverified digest.

```sh
python3 swg-tests.py confirm-node --attempt "$PRIVATE/protocol-$TOKEN/$OPERATION/ordinary" \
    --verified-save-removal-sha256 "$PROOF_SHA"
```

The normal confirmation window is 480 seconds. Missing or uncertain release preserves the affected member. The private evidence is under the same directory in observation.json and events.jsonl. Report the actual readout, limits, process exit and restoration independently to W1. A received menu does not establish a grant, trade, successful placement, capacity or removal. A baseline does not establish later state. Record a flagged delta or unsupported package as a limit. Never infer an absent command from a partial package or city membership from a missing field. An unavailable nearby terminal is not a scene-wide negative.

Banner menu requests can themselves trigger recovery on a placed item. The default performs no such request. Only if W1 has specifically reserved those exact objects and the holder independently verified unplaced, city_id zero and buildable conditions, provide a private 0600 file named unplaced-ATTEMPT.json before connecting. It must bind id, attempt, slot, generation, profile digest, unplaced true, buildable true, city_id integer zero, independent_proof SHA-256 and items with one or both exact jedi and sith object IDs as decimal strings. No item may be selected by template alone. The observer rechecks direct custody in the same actor inventory and exact template before requesting type 111 availability. It never selects any menu entry. No terminal grant, inventory alteration, world change, chat or movement is supported.

The bounded receive decoder uses [the server package declarations](https://github.com/SWG-Source/src/blob/d0cd99e0bc4aa20a61247ac2db37caf164557557/engine/server/library/codegen/package_data.txt), [baseline identifiers](https://github.com/SWG-Source/src/blob/d0cd99e0bc4aa20a61247ac2db37caf164557557/engine/shared/library/sharedNetworkMessages/src/shared/common/BaselinesMessage.h) and [map packing](https://github.com/SWG-Source/src/blob/d0cd99e0bc4aa20a61247ac2db37caf164557557/external/ours/library/archive/src/shared/AutoDeltaMap.h#L350-L363). Only the selected actor’s owner command map and directly attached player record contribute to the public assessment. No city name, actor identity, raw packet or chat text is included.

## Submission, verified release and next phase

Keep sanitized evidence and an independent restoration JSON in evidence/ATTEMPT/. Pin each. The restoration record includes id, tester, attempt, bindings, build, cleanup and observations. Observations explain the independent checks. The report repeats those fields except observations, and adds outcome (pass, partial, fail or blocked), summary, limits, evidence and release. The last two are distinct pin objects. Use explicit booleans for all seven cleanup fields.

```json
{"sessions_closed":true,"saved_or_unchanged":true,"actors_restored":true,"items_restored":true,"input_released":true,"setup_restored":true,"leases_clear":true}
```

True requires real proof of release or verified non-use. A service operation leaves the approved shared service running. Never certify another tester's session as closed. A worker reports outcome, evidence, release and returned report_sha256 immediately to W1.

```sh
pull finish --id "$ID" --attempt "$TOKEN" --file "$PRIVATE/report.json"
pull show --id "$ID"
pull collect --id "$ID" --expect "$REPORT_SHA256" --reason "$REVIEW"
pull deliver --id "$ID"
pull ack --id "$ID" --expect "$RECEIPT"
```

The tester runs finish. W1 verifies the submitted record, collects once and forwards the addressed return and receipt. Deliver reprints the committed result for safe redelivery. Only its intended requester can acknowledge. A clean worker submission frees its resources before delivery. W1 immediately reviews idle and why and dispatches other eligible work.

Advance an acknowledged preflight, health renewal or unresolved partial, blocked or aborted case only on newly reviewed evidence. Preserve the ID and original return. W1 pins an immutable JSON file in approvals/ with exactly id, requester, prior_attempt, report_sha256, scope and authority. Identify the new evidence and unmet scope. Invoke `pull advance --id "$ID" --expect "$VERSION" --file "$PRIVATE/change-ref.json" --reason "$REASON"`. Ready that new blocked version with a fresh procedure. The queue records authenticated actions and digests. These are local role attestations, not external digital signatures.

## Interruption and recovery

* W1 can block a ready case by exact version or pause dispatch with a reason. A tester can abandon a held job with exact ID, attempt and reason. Accepted work with incomplete cleanup, an expired heartbeat or uncertain ownership stays quarantined. Never transfer an active session.
* After the original tester or an authorized idle recovery tester independently verifies cleanup, submit an aborted report with matching allocation and separate release proof using `pull reconcile --id "$ID" --attempt "$TOKEN" --file "$PRIVATE/aborted.json"`. A retained driver membership requires that original supervisor process to be absent. The worker reconciles just that member. W1 independently verifies and uses `pull recover --id "$ID" --attempt "$TOKEN" --expect "$VERSION" --reason "$REVIEW"`, then collects and routes the aborted result. No automatic retry.
* For an external hold W1 uses `pull hold --id "$ID" --file "$PRIVATE/hold.json"` with world, locks and reason. Use exact canonical names like slot:alpha, account:locala, resource:radar or input:macinput. The recovery worker uses `pull hold-proof --id "$ID" --attempt "$NONCE" --file "$PRIVATE/proof-ref.json"`. The pinned evidence JSON must contain id, nonce, tester, released true and observations. W1 verifies and calls `pull unhold --id "$ID" --attempt "$NONCE" --expect "$PROOF_SHA256"`. Never clear an underlying runtime lease by deleting a queue record.

## Continuous protected Endor window

The one original W5-1185-outpost case can advance from an acknowledged preflight to a single held assignment covering staging, the approved replay with exactly one genuine reload, and restoration. No new requester record or reset of an activation. This is available only after verified target, rollback copies, activation authority, readiness and resource eligibility. Preserve existing 740/840-second safeguards and individual ordinary-mode receipts. The CLI does not execute a restart or an event.

Use the sequential plan above, the prior generation, both scene names, a designated worker with maintenance and world plus manual or gui capabilities. Add window with exactly target (the five approved baseline fields for the temporary setup), approval (pin in approvals/), rollback (pin in procedures/) and registry (expected resolved registry SHA-256). Review an exact rollback including prior absences. The worker retains the same assignment and both identity protections throughout. No playable client before W1 accepts staging. No login during a transition or after final restoration. No change to the original report build. Keep heartbeats running while waiting on checks.

Repeat the following protocol for phase stage, then reload, then restore. All pins must be different attempt-local observations. ID, attempt, tester, phase, observed and instance appear in each transition record. Independently verify the actors and ordinary state.

1. Verify zero clients, no conflicting operations, effective current generation and exact rollback. The before observation includes generation, original_instance, local_only, baseline_verified, no_conflicts, dependencies_ready, drained, rollback_verified, actors_ordinary and sessions_closed. Include current bindings and switch_count after staging. The named worker issues `pull begin-change --id "$ID" --attempt "$TOKEN" --file "$BEFORE_PIN"` once. Verify the exact returned action and target. A failed prerequisite permits no mutation. Set rollback_only true in the reload inspection only to skip the replay and go straight to approved recovery.
2. Follow only the scoped maintenance procedure on the original instance. The after observation includes action, previous generation in previous, actual new started_utc and generation, all target fields, local_only, guards_checked and the four health checks. For stage and reload, verify actual registry digest in registry, effective_read and callbacks_checked. Require evidence of the actual loaded registry and effective callback guards. For restore, verify original_configuration_restored, prior_absences_restored and event_clear.
3. Worker uses `pull end-change --id "$ID" --attempt "$TOKEN" --file "$AFTER_PIN"`. W1 reviews the actual evidence and submits `pull review-change --id "$ID" --attempt "$TOKEN" --expect "$AFTER_DIGEST" --reason "$REVIEW"`. A new verified generation is mandatory. The reservation remains held. No automatic service operation. Between changes the worker refreshes against the accepted temporary baseline and performs only the permitted steps with one active binding. Use the normal switch checks between B and A and fresh release evidence before each transition.
4. After W1 accepts final restoration, submit the normal report and separate release matching the original baseline. Early rollback cannot pass. If nothing started, an explicitly blocked clean report is possible. If interrupted, keep the quarantine. A verified restoration already performed under the approved recovery procedure can be recorded by the original tester using `pull rollback-proof --id "$ID" --attempt "$TOKEN" --file "$RECOVERY_PIN"`. Include phase, original baseline, actual generation and start, identity, inspection, health, drained, rollback_verified, actors_ordinary, sessions_closed, original_configuration_restored, prior_absences_restored, event_clear and guards_checked. Complete the normal reconcile and W1 recover path. This records an existing recovery only. Never replay an uncertain activation.

## Retain the character and free only the tester

A measured ordinary city or ship observation may have a confirmed normal client logout without independent server save and subsequent unload. Only the original authenticated tester may attach the real partial report on the same quarantined protocol attempt. Use the original private parent directory from protocol-observe. The command reads only the exact operation's observation, measured data and timeline. It never reads a profile, starts a session, edits a lease or repeats a test.

Prepare the standard report and distinct restoration record described above. Use outcome partial, sessions_closed true only for the verified local client, saved_or_unchanged false and leases_clear false. Mark unknown cleanup facts false. Record any remaining uncertainty in observations and limits, including server unload. Use pins to the existing sanitized execution evidence and matching restoration record in evidence/ATTEMPT/. Preserve original artifacts. If the existing restoration file has another schema, add a separate same-attempt record of the verified facts, leaving the original unchanged.

    python3 swg-tests.py pull attest-exit --id "$ID" --attempt "$TOKEN" --directory "$PRIVATE" --file "$REPORT"

The tester supplies W1 the returned proof digest. W1 inspects the job and independent evidence, verifies the measured scope and normal exit, then reviews the exact receipt. On a missed response inspect the saved state before retrying. A duplicate cannot replace an attached report.

    python3 swg-tests.py pull show --id "$ID"
    python3 swg-tests.py pull detach --id "$ID" --attempt "$TOKEN" --expect "$PROOF" --reason "$REVIEW"
    python3 swg-tests.py pull idle
    python3 swg-tests.py pull why

Only the tester becomes idle. The original job stays quarantined with its report, membership, private resource digests, actor, account and world conflicts. It cannot be collected as clean, count as a pass, satisfy dependencies or permit maintenance. W1 may assign unrelated compatible work normally. Missing evidence, a nonzero exit, PID reuse, a changed lease member, missing authorized reviewer or a different attempt keeps the hold. No GUI, mutating test, pair or legacy reservation is eligible.

The exit marker requires the ordered leaving and loggedOut notifications, zero client exit and removal of the empty session directory. It is a client-side observation only. It supplies no persistence, unload, relog or gameplay credit. For actual recovery require independent authoritative same-actor, same-attempt evidence of completed persistence followed by removal and all other cleanup. Use reconcile and recover as above only after verification. Prior reports remain in history. Never infer these facts from a missing log or a closed client.

Upgrade queue administration separately from any pinned driver in use. Keep all driver commands on the exact previous driver build while a membership survives. Use this release for queue administration and attestation. New engine hashes cannot join an older group. Never erase or rewrite a lease to resolve a build mismatch.
