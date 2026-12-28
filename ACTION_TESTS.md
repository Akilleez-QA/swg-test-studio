# Running the local action queue

W1 coordinates [named assignments](PULL.md) on one persistent loopback test galaxy. The named tester operates the approved client, verifies observations and submits restoration evidence. The ordinary desktop queue and Stage 5 protocol checks are unchanged. No operation grants skills or items, enrolls actors, edits a game client, controls deployment or invokes a legacy QA runner. An action check proves just its named observation. In particular the ground combat control cannot settle a pilot or projectile investigation.

## Prepare offline

Use Python 3.10+ from the Studio checkout. No account is needed for these commands. Trim the public queue to approved steps before making the private manifest. See the [one-client default and interaction requirement](README.md#client-allocation). Set `clients` to the selected slot names. The pool defaults to four and supports up to ten. The CLI also accepts `actions-template --clients 10` to choose a pool size without adding any jobs.

```sh
python3 swg-tests.py actions-template > actions.json
python3 swg-tests.py plan-node --file actions.json
python3 swg-tests.py gameplay-fixtures --file actions.json
```

The template previews several possible cases offline. Reduce it to one approved job and its explicitly named slots for each assignment. Here is one two-player operation. It requires an authorized mutual exchange with independent confirmation from both players. A single wearable or visual test uses only its designated slot. Never include actual actor identifiers or consent in a public queue.

```json
{
  "schema_version": 1, "backend": "local-parity-node", "mode": "actions",
  "clients": ["alpha","beta"],
  "runs": [
    {"id":"transfer_control","suite":"trade_roundtrip","bindings":{"first":"alpha","second":"beta"}}
  ]
}
```

Both roles of a pair reserve together. Use `resources` for any shared location, authority, fight area, additional object or fixture. Use `exclusive: true` for interference risks. Existing world barriers still apply. Every action needs explicit pins. A graphical slot belongs to one dedicated window for that queue. A protocol job cannot borrow it. Surface, process, desktop, inventory, item, hand occupant and weapon claims are added privately. The scheduler skips a blocked prerequisite and its dependents while progressing eligible jobs. Check the private preview for the resulting claims. An action queue can include the existing menu and Examine suites.

| Suite | Roles | Permitted operation and evidence |
|---|---|---|
| `trade_gift` | first, second | One direct inventory item, second offers nothing. Both verify, both complete. Confirm new ownership. Reverse the roles and return the same item. |
| `trade_roundtrip` | first, second | One item each in one exchange. Confirm swapped custody and repeat with the reversed items. |
| `trade_cancel` | first, second | After both exact peer offers, first aborts before acceptance. Require both notifications, unchanged inventory and no money or acceptance. |
| `equip_return` | wearer | SWG-1087 control only. Transfer an unmodified 2011 Lovely Bouquet into an empty right hand at arrangement 4, then return it to the same inventory at −1. |
| `equip_occupied` | wearer | Require one known different occupant plus independent server evidence. Confirm refusal before any send. This checks displacement prevention, not a server rejection. |
| `duel_clear` | attacker, target | SWG-859 eligibility control. Challenge, verify one pending direction, accept on the other client, verify both permissions, end that duel once, verify both clear. |
| `duel_strike` | attacker, target | Add one manually aimed, targeted melee action. Require matching command, recipient displays, weapon, action CRC, measured damage, authoritative HP and complete recovery. No retry. |
| `render_panel` | viewer | SWG-726 panel comparison with no input. A scoped Wine window on Mac or a dedicated native Windows client area. |
| `close_panel` | viewer | SWG-784 control. Match a known overlay, send one scoped Escape pair on an isolated Windows desktop and require both a changed region and a match to the cleared reference. |

Transfer controls can support SWG-738 or SWG-185 only with approved transferable items. Restricted reward controls remain in the read-only gameplay queue. Do not remove restrictions to prepare a test. A rendered region proves only the approved pixels, never general visual correctness, motion, identity or UI interaction outside that region.

## Authorize one private batch

1. Follow [the parity setup](README.md#local-parity-node-checks-on-macos) with the pinned library and Node v24.4.0. Use a single named slot for each independent observation. For a two-role investigation, use `node-template --visibility --slot alpha --slot beta` with its approved roles. Verify the same build, generation, actual server process lifetime, consent and clean releases. Only the assigned worker may operate the claim. Keep other cases on their own assignments. Preserve the approved graphical surface and exclude competing launches or world changes.
2. Use a 0700 tester directory outside the checkout. Generate `fixtures.json` there with umask 077 and `gameplay-fixtures`. Keep files private, 0600, regular, owned and unlinked to other paths. The tester verifies the exact server artifact, actor eligibility, loaded scene, live evidence channel, consent, reversible state and cleanup method before marking any entry `approved` and `dedicated`. Each role needs an independent `consent_sha256`. A consent digest cannot be shared by different actors. Use canonical positive decimal strings for actor and item IDs. Hash exact file bytes with SHA-256 and use lowercase hex.
3. Use a new one-use tester permit as in the README, including `queue_sha256`, `fixtures_sha256`, `admissions` (mapping each slot to the observed operation ID in its private `admitted-<slot>.json`) and a nonempty `authorized_actions` map of the exact allowed job IDs to suites. For the example use `{"transfer_control":"trade_roundtrip"}`. Omit any ineligible action. There is no fallback to ordinary observations. The earlier of the two permit expiries applies.
4. Privately check eligibility with `python3 swg-tests.py plan-node --file actions.json --permit "$PRIVATE/action.json"`. Plan for the independent evidence collector before execution. After accepting, starting and refreshing the assignment, the tester uses `python3 swg-tests.py --workspace "$PRIVATE/evidence" run-node --file actions.json --permit "$PRIVATE/action.json"`. No live session is needed for the offline tests below.

### Fixture checks

* **Trade and equipment** require an actual disposable item directly inside the specified inventory. Supply the verified shared template names, with `templates` mapping numeric template CRC strings to paths when the decoder uses CRCs. Include the actor’s own shared player template, inventory, every direct attachment and inventory child, and the incoming item for the return leg. An index of child objects alone leaves custody unverified. For trades fill `items` with each source template, `credits` with both integer cash balances, and confirm no open trade, empty transferable items and return capacity. For a gift leave both second-item fields null. Never include money. For equipment supply `slots` mapping every attached template to ordered arrangements of slot-name lists, including inventory and bouquet. The actual attachment list must agree with a fresh independent hand observation.
* **Combat** requires two ordinary consenting exterior actors, neutral, on foot, isolated from other actors, with no faction hostility, pets, pending duel, queued action, automatic attack, effects or interference. Confirm both directional flags on current authority. Strike additionally needs the independently verified ordinary weapon ID, displayed action CRC, range within 3 m, clear line of sight, a positive damage ceiling below both HP values and proof of no area effect, follow-up, proc, retaliation or other target. Without that evidence leave it blocked. Duel-only uses no weapon or display CRC and a zero ceiling. A command ACK cannot establish damage. Cross-authority, pilot, mission, faction and irreversible death cases need their own approved fixtures.
* **Graphics** requires a separately approved game process, local test character, isolated settings, idle input state digest and known panel reference. The tester checks their real correspondence. Populate `surface` with SHA-256 of the UTF-8 bytes of Python `json.dumps(binding, sort_keys=True, separators=(",", ":"))`. Set `input` to the approved idle-input evidence digest, `panel` to the reference digest and all pending counts to zero. Use `region` as [left, top, width, height] in the approved pixels. Each reference is the packed top-down RGB24 region stored as `<sha256>.rgb` beside the permit. Use per-channel integer tolerances and pixel counts with 0 ≤ max_same < min_changed ≤ region area. Flat or ambiguous frames fail.

### Evidence handshake and recovery

Follow the JSON events in the private workspace. Every job gets one private `action-request.json` with its operation, job, random attempt, build, kind, case, roles and baseline. Protocol roles additionally have separate session folders and timestamped evidence. The worker evidence collector remains independent of Studio. Never answer a request by assuming the proposed state occurred.

* On `verify_action_stage`, verify the actual state under the matching request's nonce, exact roles and authority. Within 90 seconds atomically place `<stage>.json` next to `<stage>-request.json` with the same fields and the digest of the distinct, independently captured observation in `evidence_sha256`. Write only if the evidence matches. The proof has to cover that operation, attempt and stage. The baseline stage is `ready`. Trade adds `received` and `returned` for independent owners and balances. Equipment adds `worn` and `stored` with a complete same-revision hand observation. Combat adds `pending`, `mutual` and `recovered`. Receipt and action waits are bounded. Individual trade legs expire after 30 seconds.
* Each paired send has a single-use local marker. A new conflicting notification on the parked peer can revoke the marker before the sender consumes it. This orders local observations only. In-flight server changes remain possible. Preserve the complete independent event window. Never replay an ambiguous send.
* After `verify_save_and_unload`, the tester independently confirms normal process exit, persistence, removal and absent pending state for that role with the README's `confirm-node` command. For a graphical slot verify the native worker and client closed and input is idle before confirming. A timed-out capture or key does not prove the worker is gone.
* At `verify_action_and_restoration`, atomically supply `action-receipt.json` in the job folder. Include the original action-request fields, the fresh `nonce` in `final-request.json`, plus `outcome`, `action`, `final`, `settled`, `order` and a fresh `evidence_sha256`. Trade also needs both final `credits`. Use four strictly increasing positive integer observation times for baseline, action, recovery and settlement. The final role states must match baseline exactly. For a verified recovery after failure use `outcome: "aborted"`, `action: null`. Positive and negative action projections are defined by [the validator](swg_test_studio/action_guard.py) and [synthetic shapes](tests/test_action_guard.py). Those examples never authorize a receipt. Cleanup requests allow eight minutes each. Reuse of an evidence digest anywhere in the action window is rejected.
* On `reconcile_bound_action`, check the original actors and items, actual pending or completed trade, both balances, both duel flags, health, effects and worker exits before any reuse. Stop new activity on an unsafe state. The coordinator does not retry, silently reverse an uncertain transfer, issue a second attack or trust logout to clear a duel. Cancellation blocks further work and leaves cleanup available. A proved recovery can release a failed job. Unverified recovery retains the realm lease for reconciliation.

## Batch independent observations

The earlier historical lifecycle collector established saves, removals and exits in a temporary test build. It is retired. It never measured all the action states below. Studio has **no automatic live server observer**. The tester must already have a trusted, complete and current evidence source for each enabled case. The inbox joins privately normalized observations to pending requests and writes the receipts. It never reads the game database, starts an observer or fills observed fields from a request.

Use the private batch evidence folder printed by `batch_started` as `$OPERATION`. At each stage the worker can collect several independent observations into one private file. The discovery command returns only correlation tags and, where applicable, the release slot and role or the inventory revision. It deliberately omits proposed answers. Treat all tags and digests as private.

```sh
python3 swg-tests.py action-pending --operation "$OPERATION"
python3 swg-tests.py action-evidence --operation "$OPERATION" --file "$PRIVATE/wave.json"
# Only after the worker reviews these exact independent observations and approves the file digest
python3 swg-tests.py action-evidence --operation "$OPERATION" --file "$PRIVATE/wave.json" \
  --submit-reviewed-sha256 "$REVIEWED_SHA256"
```

The first evidence call checks only. Submission requires the separately approved lowercase SHA-256 of the exact file bytes. No digest is generated for approval by the command. Use a 0600 file under a private 0700 folder. A wave is one JSON object with `operation` equal to the batch name and `observations` containing 1–16 records in any order, up to 256 KiB total. The records have exactly these fields.

| Fields | Supplied by |
|---|---|
| `job`, `attempt`, `stage`, `nonce` | Challenge tags from the active operation. Release uses the parent job ID with the individual role nonce. |
| `build`, `kind`, `case`, `roles` | The tester independently verifies the loaded binary SHA-256, actual operation and case and the complete role-to-character mapping. |
| `evidence_sha256` | Digest of the worker’s distinct independent evidence for this observation, covering its correlation tags. No shared digest for a whole batch. |
| `data` | The independent measurement for that stage, as detailed below. Never use the requested state as the observation. |

* For **ready**, supply the observed role states matching the actor baseline schema from the fixture generator. For trades use `owners` (the role states) and `credits` (both cash balances). For a viewer verify the exact live surface, actor, input digest, panel and idle counts. Combat requires both actor IDs, HP, pending and active duel state, hostility, queue and effect checks.
* For **received** and **returned**, measure fresh `owners` and `credits` from actual possession, template and parent evidence for every item. For **equipment** at ready, worn and stored, provide `view` with independently identified `actor` and the matching client `generation` and `revision`, plus `wearer` (actual role state), `complete` true and `hold_r` as the actual item ID or null. Require a complete attachment map and held-item witness on that revision.
* For combat **pending**, supply `challenger`, `respondent`, directional `pending` count and `mutual` boolean. For **mutual**, supply `roles`, current `hp` by role, `only_this_duel` and the independently verified `safety` settings matching the combat options. For **recovered** supply both actual role states after settlement. Verify both directional flags directly. A false conjunction cannot exclude one residual flag.
* For **release**, provide `role`, `slot`, `actor` and explicit booleans `saved`, `removed`, `no_pending`, `exited`. A viewer also requires `worker_exited` and `input_idle`. This is a batched alternative to the per-role confirm command. Use one method per release.
* For **final**, provide independently observed `baseline`, `outcome`, `action`, `final`, `settled` and `order` plus trade `credits` where applicable. The schema follows the evidence handshake above. Use the final challenge nonce. Report uncertainty to the operator and retain the lease. A fully proved recovery can use the explicit aborted outcome.

The CLI reports each row by input index with matched, submitted or blocked status. It never prints the observed values. A wrong nonce, changed scope or retired lease cannot authorize a write. A malformed batch or repeated nonce or digest fails closed. Otherwise an unmatched observation stays blocked while unrelated valid records can proceed. Existing receipts are never overwritten. Use a new reviewed wave for any outstanding records. No timing or permission check is relaxed. See `tests/test_action_evidence.py` for a synthetic four-slot example with 20 records in five waves.

## Window-only workflows

**Existing Mac/Wine evidence** requires no game or desktop access. The tester privately supplies a game-window-only frame, independent reference and separate approval of the exact receipt bytes. Do not supply a whole desktop or a crop from one. The receipt is a 0600 JSON file in a private 0700 directory with keys `window_only` true, `surface` digest, `width`, `height`, `encoding` (`rgb`, `png` or `jpg`), `image_sha256`, `panel_sha256`, `region`, `tolerance`, `max_same`, `min_changed` and `expect` (`same` or `changed`). Store the full window as `<image_sha256>.<encoding>` and the approved region as `<panel_sha256>.rgb`. PNG and JPEG use the macOS 14+ Swift ImageIO decoder with upright orientation and dimensions up to 4096. RGB is tightly packed sRGB. Approval and image provenance come from the authorized tester. The tool returns a pixel comparison and cannot attest who made the capture.

```sh
python3 swg-tests.py review-frame --file "$PRIVATE/window.json" --approved-sha256 "$RECEIPT_SHA256"
```

**Scoped Mac capture** uses platform `mac` and a binding with `pid`, `window`, `launch_ms` (Unix milliseconds), absolute Wine `executable`, `title_sha256`, `width` and `height`. The executable must be an approved Wine loader. Require the same active, unlocked client window with existing screen capture permission, Swift compiler and macOS 14+. ScreenCaptureKit targets the single window and rechecks identity. No Mac input, desktop fallback or request for additional privileges.

**Native Windows** uses platform `win32`, an already-running approved isolated SwgClient_r.exe and binding fields `hwnd`, `pid`, `created_100ns`, `executable`, `width`, `height`, `desktop`. The worker must run on the same dedicated, noninteractive, non-default desktop. Use a private local mounted evidence folder with create-only semantics and owner-only permissions visible to the Mac supervisor. No network listener. For Escape, require independent baseline and overlay references and both approvals. The tester starts exactly one native worker with the digest from `verify_native_surface` on the trusted coordinator channel.

```powershell
python swg-tests.py surface-once --attempt "$env:ATTEMPT" --approved-sha256 "$env:APPROVED_SHA256"
```

The supervisor validates the claim under the lease and arms that exact request. The worker checks identity before capture, keydown and release. No focus switching or global keyboard events. A hung PrintWindow, rejected key or nonrendering surface requires worker reconciliation. Wine is not a native Windows input host. The action suites have offline test coverage only until the worker confirms a live window.

## Offline regression

With Node 24 and Python 3.10+, run `python3 -m unittest discover -s tests -p 'test_actions.py' -v` for synthetic production-scheduler workflows. Run `node --test tests/*.test.mjs` for the typed packet, evidence and custody contracts. The tests use temporary profiles, synthetic game peers and mocked graphical APIs. They need no game installation.

## Interrupted startup

After verifying independent release and settlement, submit an aborted final observation even if the job stopped before the ready gate. Use the original actor and item snapshot, the actual restored state and independent cash balances. The final challenge carries the bound original credits. It never supplies measured evidence. An aborted job stays failed. Missing restoration or an unmatched release retains the lease.
