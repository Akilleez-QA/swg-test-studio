# Additional protocol operators

If historical aliases have no identity mapping, replace `legacy` on both
bind and resolve with `disjoint=verify_separation`. The trusted host receives
one scope per manual entry with instance, epoch, generation, tester, slot,
identity, registration, alias, row and kind. For `registration` authenticate
the unchanged profile and proof that its actor and account were distinct
from this exact manual entry at registration. For `first-use` verify a fresh
unique account and character independently against that entry. Return the
same pinned results, approvals or evidence reference for that scope on each
check. Raise on missing coverage. Studio verifies file integrity and binds
the scope and reference. Only the host can authenticate what the source
establishes. An unknown ID or a boolean cannot establish separation.

Run `python3 -IB qa_launcher/pool1468/check1468.py` for synthetic coverage.
The deployed overlay runs beside the approved launcher, board reader and
continuity module. Supply the site-owned, immutable pool_policy.REF for
the signed supervisor approval and its six unique public routes. Omit this
policy and the launcher fails closed. No live routes or workflows ship here.

The manager's existing authenticated selection authorizes **enroll** once.
It creates six separate local workflow selections using the existing private
store and registers fresh-only protocol members using the normal authorization
validator. It does not replace requester profiles, change historical
assignments or give these selections legacy board access. **capacity** shows
charged, unreserved slots and managed roles. Each tester uses **check** in
their own designated launcher. This verifies local readiness only.

For an assignment validate the deployment, role, job and ownership again,
and charge one slot per actor under the shared ten-client ceiling. Keep the
integration operator unavailable during builds. Never schedule a new role
on an older server with an incompatible actor-to-recipe mapping.

### Dedicated ordinary profiles

Import `ordinary_profiles` from this launcher with its existing local policy,
managed selection and disposable module paths. These functions run inside
the host's authenticated board transaction with current board time. Commit
only the original state on success. Roll back on any exception.

* The manager calls `bind(root, state, tester, slot, directory, approval=ref,
  expected=identity, roles=roles, legacy=verify_old)`. Choose a verified
  unassigned registration or an additional dedicated private profile.
  The host checks that the approval covers this exact owner, profile,
  role set and deployment. Supply independent expected commitments in the
  shape returned by `describe(directory, slot)`. Keep private files outside
  the board. For old rows lacking a profile, `verify_old(alias, row)` must
  independently attest the same three commitments for that old row or
  raise. Keep the original aliased profile available in the same directory.
  Binding records commitments only. It neither creates a game account nor
  transfers ownership. Existing members and the legacy roster stay intact.
* Use `view(root, state, tester, slot)` only as a temporary plan validation
  view. Never save its projected setup or members. For a ready single-role
  protocol plan naming just this slot, use
  `assign(root, state, tester, slot, {"id": key, "version": version}, live=live)`.
  Retain the returned attempt. Existing locks include both the original
  aliases and the actual actor and account for an aliased profile.
* The tester uses `select(root, state, tester)` and
  `transition(root, con, state, tester, slot, key=key, attempt=attempt,
  action=action, live=live)` for claim and start. For refresh pass
  `data=receipt` from the ordinary health check. At launch call
  `resolve(root, state, tester, slot, directory, key=key, attempt=attempt,
  live=live, legacy=verify_old)`. Keep the returned profile private.
  Revalidate with the same arguments and `owner=driver_owner` inside
  the active supervisor. The host retains driver acquisition and teardown.
* Hold the shared driver gate while checking conflicts, admitting and
  reserving. The host verifies owner, attempt, resource commitments and
  locks against the actual driver lease. Supply one (attempt, outstanding
  client count) pair per verified operation in `live`, including detached
  continuations, uncertain clients and off-board activity. Use an empty
  sequence only for verified absence. Reject ambiguous mirrors. The
  `charged(state, live)` check adds only usage beyond each matching
  board charge. All launchers must use the same gate and count before
  admitting clients. Inactive registrations consume no client seats.

If historical aliases have no identity mapping, replace `legacy` on both
bind and resolve with `disjoint=verify_separation`. The trusted host receives
one scope per manual entry with instance, epoch, generation, tester, slot,
identity, registration, alias, row and kind. For `registration` authenticate
the unchanged profile and proof that its actor and account were distinct
from this exact manual entry at registration. For `first-use` verify a fresh
unique account and character independently against that entry. Return the
same pinned results, approvals or evidence reference for that scope on each
check. Raise on missing coverage. Studio verifies file integrity and binds
the scope and reference. Only the host can authenticate what the source
establishes. An unknown ID or a boolean cannot establish separation.

Run `python3 -IB qa_launcher/pool1468/check1468.py` for synthetic coverage.

### Reserve an empty QA account before Create

Use `ordinary_accounts` under the same authenticated transactions and
shared driver gate. The host chooses an available private lower-case QA
username accepted by the ordinary empty-roster path and checks the private
profile filename is unused. The account commitment is `account(username)`.
Keep usernames, handoffs, credentials and profile files private.

1. The manager calls `reserve(root,state,tester,slot,key=key,username=username,
   approval=ref,expires=expiry,live=live,verify=verify,role=role)`. Use a
   separate unused attempt for the supplied case. The returned row includes
   the generated attempt. Commit before handing off. The host's trusted
   `verify(scope)` authenticates the exact case, tester, private account,
   approvals, allocation and disjointness including manual aliases and
   original profiles. It returns the same pinned results, approvals or
   evidence reference for this operation on each check. Raise on uncertainty.
2. The selected tester calls `claim(root,state,attempt,username=username,
   live=live,verify=verify)` once. Commit the consumed hold before starting
   one host-controlled process. Recheck with `current` using the same
   arguments. The host independently verifies its operation, driver owner,
   reservation, selection and settings on every use. Pass the complete
   claimed row unchanged to `createReserved(request,client,authorization,row)`
   in `disposable/character_entry.mjs`. Supply normal Create settings with
   the same expiry, username and role, omit roster, and use mode create.
   The synchronous `authorization.current(grant,row)` must confirm that
   exact current selection. Never launch from a saved consumed row.
3. The ordinary client checks the empty roster, sends once and verifies
   the new ID, account, galaxy and body on a new roster. Only a created
   result carries a private binding from `takeEnrollment`. After confirmed
   driver exit, the manager takes this exact handoff directly from the
   trusted host process and calls `complete(root,state,attempt,directory,
   binding=binding,scene=scene,live=live,verify=verify,disjoint=verify_separation)`.
   Supply the actual verified scene. Never accept a caller-edited receipt.
   The manager saves the private profile exclusively and converts the hold
   into the ordinary binding. Use the dedicated assignment path above.

On refusal, interrupted creation, lost confirmation, or failed conversion,
retain the hold. Reconcile privately before any further action. A profile
file can remain after a failed commit. Never overwrite it or repeat Create.
This workflow grants no World entry and does not change append or modify.

### Separate private profile directories

When an original aliased registration lives outside the selected profile
directory, supply the same `original(alias, registered_row)` callback to
`bind`, `complete` or `recover_saved` and later `resolve`. The trusted
host authenticates the registration and returns only the three commitments
from `ordinary_profiles.describe(protected_original_directory, alias)`.
Studio checks both aliases, the original digest and actual identity
disjointness, and compares the same commitments again on resolution.
The callback must raise if the original cannot be authenticated. No private
file needs to move. Existing same-directory bindings keep their original
lookup when the callback is omitted.

New completions validate identity and conflicts before exclusive save.
For an exact file left by a confirmed post-save rejection, use
`ordinary_accounts.recover_saved` with the same arguments as `complete`
and a required `rejected(scope)` callback. Authenticate the original failure
and its exact scope (stage, key, tester, attempt, slot, reservation digest,
handoff digest and identity commitments). Return the pinned results or
evidence reference or raise. The host must independently verify the original
handoff, measured scene, logout and driver exit. All normal authority,
expiry, health and exclusivity requirements remain. Recovery only reads the
existing private file. Missing, changed or previously converted profiles
cannot be recovered this way. Retain the consumed hold on any failure.

A manager recording an already closed operation after expiry supplies
`closed(scope)` to complete or recover_saved. Independently authenticate
the exact key, tester, slot, attempt, reservation and handoff digests,
identity, issued, expires and created_ms. Verify the original authorization,
successful actor and scene observation, ordinary logout and driver exit.
Return exactly observed_ms, logout_ms, exit_ms and source (a pinned results
or evidence reference). Times are UTC milliseconds ordered from creation
through exit, all before expiry. This administrative conversion uses the
verified historical closure instead of current session freshness. All other
checks remain, including generation and the original verified source.
Claim, current and World access cannot use this proof.

### Renew an expired unused reservation

Only the manager inside the original authenticated transaction and shared
driver gate calls `ordinary_accounts.renew(root,state,attempt,expected=digest,
username=username,expires=expiry,live=live,verify=verify,unused=unused)`.
Supply the independently retained fingerprint of the complete original
reserved row. The trusted host's `unused(original)` must verify exact issue,
uninterrupted unclaimed history, absence of driver, session and creation
in every ledger through the current gate, and return the pinned results or
evidence reference. Raise if any fact is unknown. The normal `verify` callback
authenticates historical issuance and the new reservation separately.
The replacement preserves the original approval, tester, case, role, slot,
account and deployment. Commit before returning the new attempt to the
tester. Only that attempt can be claimed. The predecessor and evidence
remain in ordinary_account_renewals. Consumed or bound rows cannot renew.

### Close a failed enrollment with a later verified empty roster

Manager only, under the same authenticated transaction and driver gate,
call `ordinary_accounts.close_empty(root,state,attempt,expected=digest,
username=username,live=live,verify=verify,empty=empty)`. Supply the exact
consumed row digest. Authenticate the original scope through verify.
The trusted empty callback receives the consumed row and must establish
the exact failed process exit, no World entry, no unresolved creation,
no driver and a subsequent successful authoritative empty roster on that
same account. Return exit_ms, observed_ms and a pinned results or evidence
source, or raise if uncertain. This records spent-empty and removes only
that hold. A new reservation requires a distinct approved account and a
new attempt. This operation grants no access or retry.

### Additional participants on an ordinary protocol job

Use `ordinary_participants` inside the same authenticated host transactions
and driver gate. Each tester retains a separate dedicated binding and process.
Apply the same live-client accounting and approval checks as for single
profiles. The lead uses the existing ordinary_profiles path unchanged.

* The manager calls `attach(root,state,key=key,attempt=lead_attempt,
  expected=lead_digest,participants={tester:slot},approval=ref,live=live,
  verify=verify)` once for all additional participants. Supply the fingerprint
  of the current assigned, claimed or running lead job. Each additional
  tester must qualify for the same ordinary role. The returned map gives
  each tester its own participant attempt, also its hold key. Attachment
  preserves the original lead digest. The host checks the exact lead,
  participant set, slots, permissions, work and independent reservations
  in `verify(scope)` at every stage and returns a stable pinned approval,
  evidence or results reference. It must raise on any uncertainty.
* Each participant calls `claim(root,state,tester,key=key,attempt=token,
  live=live,verify=verify)`. For subsequent methods reuse those keywords
  with fresh live evidence. After lead start and health refresh, use
  `resolve(root,state,tester,slot,directory,...)` with the normal profile
  verifiers. Bind the dedicated host driver with
  `start(root,state,tester,...,owner=owner)` before launch. The owner
  includes the actual pid, a single-slot pool and unique operation.
  Revalidate via resolve with that same owner while active.
* Once that exact client and driver have exited, call
  `finish(root,state,tester,...,closed=closed)`. The trusted verifier
  receives the hold copy, verifies exact ownership, confirmed logout,
  driver exit and no outstanding activity, and returns a pinned evidence
  or results reference. Uncertain participants stay held. Participant
  finish removes only that hold. Only the lead submits the original
  result once every participant has ended.
