# Automatic test characters

W1 assigns compatible cases independently on the same isolated galaxy. A tester
uses their own board identity, the approved local operator environment and a
fresh client. The tester never needs a prior account, profile, alias or game
password. The supervisor creates a random ordinary QA identity, requires an
empty roster, requests one normal character and verifies it on the new roster.
It binds that identity to the signed assignment before requesting test setup.

This operator targets the C810COMMON QA package on the original shared
instance. W1 must have accepted the measured forward transition from
C766COMMON. It changes one QA class. The operator verifies the signed service
record and all 22 readback fields, including the actual new generation. An offline
manifest, pre-update service or rollback cannot open a job. Use the same approved
Studio release for all members of a running driver group. Do not overwrite an
active installation, change the persistent lease or copy the board.

## Supported requests

These are additional phases on existing cases. The version is the prior
record that must remain intact. All four use one player.

| Case | Prior version | Tester | Recipe | Proof |
| --- | ---: | --- | --- | --- |
| Controller-P03-727 | 10 | W3 | medic727 | Rank 1 Reckless Stimulation, actual Health cost and Action gain |
| Controller-P01-77 | 15 | W8 | palace77 | Uncredited exterior approach, six room entries and current quest evidence |
| W3-1002-scout | 134 | W7 | scout1002 | Pending glove, normal Confirm, regular equipped slot, wearer and No Trade |
| Controller-P02-89 | 62 | W2 | jedi89 | Flurry before the setup change, Strike and Flurry after, same NPC and saber |

The Medic needs CL26 and the specified expertise tree. A valid cast should
cost 1,100 Health and restore 1,000 Action. Report actual deltas, command
receipts, feedback and timing. The Jedi comparison requires the real matched
rolls and controls. Keep threat or other related ticket criteria unknown
unless the observation independently proves them. Never infer a pass from setup.

## W1

Use the existing SWG_PULL_BOARD, SWG_PULL_ACTOR and SWG_PULL_KEY_FILE for each
role. The local board is cooperative. Use a trusted OS account and private
folders. Keep work files and transport descriptors outside the board. Never
send private values to other testers.

Prepare an assignments file containing the recipe and tester, for example
`{"recipe":"medic727","tester":"W3"}`. The pinned recipe expands this to the
actual prerequisites and proof. An optional explicit field must match the
recipe. Arbitrary commands and character selection are unsupported.

```sh
python3 -B fresh.py request --case "$ID" --expect "$PRIOR_VERSION" --input "$INPUT"
python3 -B fresh.py status --case "$ID"
python3 -B fresh.py assign --case "$ID" --expected "$REQUEST_SHA"
```

Skip request if already recorded. Use the request_sha returned by status.
Send each named tester the exact case and attempt. Repeated dispatch returns
the same current offer. An expired unclaimed offer gets a different attempt.
Assignments use a serialized board transaction. They never hold that transaction
over character creation, setup or gameplay.

Up to ten concurrent QA clients share capacity. A slot is a client allocation,
never an interchangeable identity. The allocator can reserve a complete pair
only with a separately verified two-player interaction, its reason and both
roles. None of these four recipes accepts an extra player. A new interaction
also needs its own supported client and server recipe.

## Named tester

Use the approved local macOS foreground terminal. The local QA operator needs
the verified SWG_QA220_VOLUME descriptor for this generation, the existing
colima-swg-parity transport and the exact pinned local client library. The
private parent directory must be owned by the operator with mode 0700.
Use the same Python and Node runtimes as the local Studio protocol driver.

```sh
python3 -B fresh.py run --case "$ID" --attempt "$ATTEMPT" --work "$PRIVATE_PARENT" --library "$CLIENT_LIBRARY"
```

Press Return once at the Enter World prompt within 20 seconds. The activity
report is bound to this foreground action and this client. No automated keepalive
or artificial activity. The supervisor checks ordinary status and the measured
setup and dispatches each authorized gameplay action at most once. Let it perform
the ordinary exit. Send the real result to W1. On a stop, preserve the original
attempt and report its stage. Never reissue a permit or replay an uncertain send.

## W1 collection and turnover

```sh
python3 -B fresh.py status --case "$ID"
python3 -B fresh.py collect --case "$ID" --expected "$EXPECTED" --outcome "$OUTCOME" --summary "$FACTS"
```

Use the expected observation digest and one of pass, fail or partial. Review
the evidence and immediately relay the requester-addressed return. Collection
can occur before disposal. A process end and an ordinary logout are distinct.
A stopped disposable stays retired. Its slot is reusable after the process ends.
An uncertain peer and its own resources stay isolated. A tester can take an
independent job once free. Historical characters are never selected again.
An accepted operation that disappears without an end record remains protected.

For a real setup correction, after a retired pre-action partial, W1 uses
`python3 -B fresh.py corrected --case "$ID" --expected "$EXPECTED"`. This preserves
the prior attempt and allocates the next fresh offer. The named operator uses
the new attempt once. Unchanged setup or an authorized gameplay action refuses
replacement. There is no diagnostic login or automatic retry of a game action.

## Independent login notices

The client leaves the verified veteran reminder, expertise reset display and
Chronicles information page unanswered. It never selects a reward, accepts
terms, dismisses a notice or reuses its ID for the glove confirmation.
Changed or unknown choices remain protected. For a blocked setup, report
only the fixed dialog category fields when available. Keep text, IDs, page
data and account details private. A missing category stays unknown.

A Palace arrival can include a second scene load during the authorized
placement. The observer checks the expected exterior before rebinding to
the current actor, discards old clocks and obtains all eligibility facts
again before walking. The Medic requires the real learned rank and observed
Action deficit. Incidental startup skill changes cannot establish either fact.

## Account name format

The server's [15-byte account name limit](https://github.com/SWG-Source/src/blob/d0cd99e0bc4aa20a61247ac2db37caf164557557/external/3rd/library/platform/projects/Session/CommonAPI/CommonAPI.cpp#L6)
includes the prefix. Studio generates `qa` and 13 random lowercase ASCII letters
or digits. The human character's display name is separate. The login response
must return the generated account, an empty roster and one online local galaxy.
A newly created character must match the exact confirmed roster entry.

## If character creation stops

Use an authorized local operator terminal with loopback UDP access. The child
checks its local UDP route before acceptance, without sending a packet. A
local-udp-denied or local-udp-unavailable stop preserves the unspent offer.
The local check cannot establish availability of the server or its response.
After acceptance the single login distinguishes denial, incompatible version,
server rejection, incomplete response, closed connection and malformed data.
An explicit empty roster is required. A missing roster never establishes that
the account is empty. If creation is uncertain, isolate that identity and
retain the receipt. Never repeat a creation packet or gameplay action.

## One remaining Scout observation

For the signed L822 partial only, W1 may use the one authorized continuation
on the accepted C810 service. Run in the same release as the tester.

```sh
python3 -B fresh.py scout826 --case W3-1002-scout --expected 29badbf699b818ad3d9cd6f31ee9bd26d151e7601a7c47ad00618032e340c9b4
```

This operation checks v31, collection, ordinary exit, actor creation and the
single spent equip authorization. It preserves the retired report and assigns
W7 one fresh disposable. Use the ordinary run and collection steps above on
that new offer. No action is permitted on the old player or item.

The client correlates the exact new Pending glove and its regular inventory
with the transfer command and its own fresh, stock BioLink prompt. It leaves
verified display-only notices unanswered. Unknown choices, conflicting pages,
uncertain delivery and custody changes stop the operation. A verdict needs
the post-confirmation wearer, actual regular gloves slot and No Trade together.

## Additional signed requests

The existing SWG-400 and SWG-68 test documents can supply W1 requests directly.
From the repository root run the applicable command once.

```sh
PYTHONPATH=. python3 -B disposable/intake825.py request --case Controller-P09-400 --expected ad19cbde5eadab9b83d288317f7d072ff283f1e49d847c075d41b7e744e098e5
PYTHONPATH=. python3 -B disposable/intake825.py request --case Controller-P09-68 --expected cfea65260d98047d4774933e45ce8d635d0b83f18be1669eadc7bca0c01e2656
```

W2 requires one Medic and one ally together for both Burst distances.
W7 uses one fresh Cache player per branch, Imperial followed by Rebel.
Each queued receipt preserves the original source and request hash. C810
does not implement these setups. Intake alone allocates no actors or service.

## Offline checks

Run from this source tree with Python 3.11 or newer, Node with module hook support
and STUDIO_TEST_LIBRARY set to the approved, hash-matched SWG client source for
the wire tests. All accounts, transport, world events and boards in the tests
are synthetic.

```sh
PYTHONPATH=.:disposable python3 -B -m unittest discover -s disposable/tests
node --test disposable/tests/*.mjs
```

The worker templates under disposable are source inputs for the constrained
adapters. Use fresh.py for execution. Keep line endings intact for hash checks.
