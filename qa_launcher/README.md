# Mac owner recovery and registered QA launch

For the existing cooperative local Studio board only. A macOS account must
already own the original private board directory, database and root and be
the current console user. Owner recovery uses a new LocalAuthentication
device-owner challenge on that Mac. Never enter a password into Studio.
No user, capability, game permission, server or client is created by recovery.

The board-owning **OS account is the security boundary**. This is not
adversarial isolation between processes under one UID. The four approved
thread labels in the private deployment's routes.json prevent accidental
cross-role launches. They are not an authentication mechanism. Do not install
on a shared untrusted login. Retain the owner-approved routing file locally.
It maps each existing W1, W2, W3 and W8 label to its existing unique channel.
A changed routing file invalidates managed startup. No routing file or
workflow secret belongs in source control.

Run from the approved local deployment in the W1 coordinator context.

    python3 -IB qa_launcher/recovery.py --board "$BOARD" --preview
    python3 -IB qa_launcher/recovery.py --board "$BOARD" --confirm "$TAG"

Use the preview's short commitment. Only run confirmation once, when the
owner is present. Verify the matching tag and four roles in the OS sheet.
Cancellation, an active participant, changed board or storage failure stops
the transaction. The transaction advances the board format to 2. An audited rotation chain
selects current authentication separately from the immutable manager and
member records. The new reader rejects superseded selections. Retired format
1 clients reject the upgraded board. Keep the SWG-185 protection installed.
Use the same explicit --roles W1,W3,W8 on preview and confirmation to leave
W2 unchanged if W2 is occupied. W1 alone is also supported.
Check a stopped or completed operation before proceeding with
python3 -IB qa_launcher/status.py "$BOARD" "$TAG". The existing
make_key and key_hash interfaces use a distinct private directory per board,
role and revision in the owner's home (0700 directory, 0600 file). Never
search for old files. An interrupted write before commit leaves only inert
unreferenced files. Review signed status before any further operation.

The application directory is packaged in the existing signed C1210 release.
The included m27.patch is the integration delta relative to that distribution,
not a stand-alone game driver. Apply to an idle staging copy only and copy
qa_launcher and the matching swg_test_studio/authority.py and
swg_test_studio/pull_board.py into it, retaining the original sibling dependency layout.
Do not edit an active release. Keep the original releases for historical
comparisons. The registered Python and JS adapters share a pinned plans.json,
and the dispatch revision includes the launcher and plans. New plans require
matching supported server setup and operator adapters on the same service.

    python3 -IB qa_launcher/managed.py "$BOARD" check
    python3 -IB qa_launcher/managed.py "$BOARD" pull show --id Controller-realm-health
    python3 -IB qa_launcher/managed.py "$BOARD" ready
    python3 -IB qa_launcher/managed.py "$BOARD" launch

Use check from each original operator's own clean terminal. W1 and W2 use
their normal pull health procedure. After health collection, W1, W3 and W8 use ready to verify the measured
M27 generation and the pinned current service health receipt. The launcher
selects only the owner-prepared E220 descriptor indexed by that full
generation under the account's private Studio directory. It verifies the
package at SWGProjects/swg-web-client against parity_modules.json and
creates disjoint role and generation work folders for W3 and W8. A stale
export stops selection. Start in a clean terminal. No key, descriptor path or
individual tester directory needs to be shared. The game exchange still
checks the actual directory device, inode and service UID before publication.
W1 launch displays current rows. W3 and W8 launch independently. Once current service health and each tester's
readiness are verified, W1 enters assign followed by the exact registered
case ID. Only the new ten-character prefix is relayed. An interrupted wait
can be reopened in a new terminal against the same current unentered offer.
No restart after a birth, game entry or expired offer. Existing C766
guards still apply. Use managed.py BOARD result CASE for W1 read-only review.
Collection uses the normal signed fresh collect arguments
after managed.py BOARD. No duplicate proof, archived actor or parallel same-role
operator is authorized.

Synthetic checks run with python3 -B -m unittest qa_launcher.test_recovery
and, in the C1210 distribution, qa_launcher.test_launch and test_phase1210.
Only synthetic data and mocked device authentication are used by the tests.

For the complete synthetic history rehearsal, copy qa_launcher/verify_history.py
to test_after1233.py in the staged C1210 root alongside test_transition1198.py
and run python3 -B -m unittest test_after1233 there. Use synthetic routes for
the test distribution. The rehearsal uses the original temporary board
constructors, the updated reader after rotation, both independent assignments,
and the original parked checkpoint comparison. It never launches a game.

## Existing M27 paired offers after owner recovery

Use the measured driver entry for the two retained L1247 offers. The
engine generation includes the entire driver source directory. Adding a
new authentication reader there also changes the computed group. Keep
the original common1198-studio sibling intact. Run check1250.py in a
separate process in the staged distribution to verify the engine and
synthetic conflict rejections. Do not run from the repository alone.

    python3 -IB qa_launcher/check1250.py
    python3 -IB qa_launcher/driver1250.py "$BOARD" match
    python3 -IB qa_launcher/driver1250.py "$BOARD" launch

W1 uses match only. Each named tester uses launch only on dispatch. The
measured engine is loaded from the original distribution after checking
both complete source sets. Authentication and transactions always use the
current reader. The two public attempt prefixes constrain selection and
never confer authority. The operator still verifies assignment, full
attempt, signed release, current health, foreground input, lease group,
resource isolation and actual account and actor admission. A changed or
started offer is ineligible. No membership or lease is rewritten by match.

### M27 vendor entry correction

Apply entry1256.patch once to a separate copy of the approved
registered1230-studio host named entry1256-studio beside it. Keep the
original common1198-studio engine and registered1230-studio launcher
intact. The copy references the existing routing labels in place. It
requires the original managed role and verified current service.
The patch is an overlay for that distribution, not a standalone host.

    python3 -B -m unittest test_cr1256 test_holds1258 test_entry1256
    python3 -IB qa_launcher/holds1258.py "$BOARD"
    python3 -IB qa_launcher/entry1256.py "$BOARD" review

The last two commands are manager-only reads. The historical test uses
a temporary synthetic board. Only the collected pre-entry vendor failure
qualifies. Keep the other terminal case retired. On dispatch W8 stages
the launch command in its approved interactive terminal. W1 offers only
after current health and the staged operator are ready.

    python3 -IB qa_launcher/entry1256.py "$BOARD" launch
    python3 -IB qa_launcher/entry1256.py "$BOARD" offer

W8 submits the new offer prefix at the line prompt. At the separate raw
Enter World prompt send one carriage return (0x0D) only. LF, CRLF,
unrelated input and stale authorization stop the operation. Preserve
all outcomes and use the same copy for managed result and collection.

Apply file1267.patch to the corrected copy for the specific retired
L1265 vendor hold. W1 can verify the full observation digest from the
signed result with no mutation, then file that partial result once.

    python3 -IB qa_launcher/file1267.py "$BOARD" check "$HASH"
    python3 -IB qa_launcher/file1267.py "$BOARD" collect "$HASH"

Stop if the check fails. Only the exact retired, logged-out, unmeasured
vendor clearance stop qualifies. Neither command enters the game.

### W7 continuity and the M28 QA distribution

Apply to a separate copy of the previously verified entry1256 distribution
including file1267. Keep entry1256-studio, registered1230-studio and the
original driver in common1198-studio as unchanged siblings. The patches
depend on the existing local distribution and sealed W4 package.

1. Apply continuity1277.patch. The public template omits the site-specific
   W7 routing label. Site maintainers must pin the original approved public
   label in continuity1277.py before verifying the installation. No private
   selection belongs in source. Existing W7 continuity must not be repeated.
2. Apply maintenance1268.patch. Follow OPERATIONS1268.md only on the
   appointed board. The signed plan must depend exclusively on
   Controller-iter27-maintenance. The operator checks both server binaries,
   all 281 forward changes, 264 originals and 17 inverse absences.
3. Make a separate copy for jobs1268.patch. Follow JOBS1268.md only after
   measured forward acceptance. Each fresh operation retains the complete
   preceding history. W3 and W8 have independent P13 sites. W7 uses one
   measured approach to one survey point. No automatic dispatch or replay.

Use git apply --check before each patch. Focused synthetic checks in the
operator copy use python3 -B -m unittest test_host1268 test_jobs1268
test_seal1268 test_cr1256 test_continuity1277 qa_launcher.test_recovery
and node test_walk1268.mjs. The local appointment and sealed inputs are
required for seal verification. These checks do not demonstrate gameplay.

### Market guard diagnostics

Apply guard1302.patch to an idle operator copy after jobs1268.patch.
The W7 market waiting loop uses authenticated read-only snapshots. The
full precheck, Return and post-input transactions remain required. The
20-second deadline, same foreground device, single raw Return and
pending signal checks remain in effect. Earlier final-guard stops cannot
be classified retroactively. This change creates no successor offer.

Run python3 -B -m unittest test_guard1302 tests.test_enter616 test_cr1256
test_host1268 test_jobs1268 from that copy.
