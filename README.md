# SWG Test Studio

A standalone local desktop application and CLI for SWG test authoring, existing
ELF64 protocol-driver execution and opt-in server-side gameplay observations.
The Windows game client is unchanged.

## Build a queue from capabilities

Every tester can author a draft offline. No ticket key, preset, prior run or
board is needed. The tester supplies the roles, setup, observations and any
expected values. These commands only print JSON.

```sh
python3 -m swg_test_studio capabilities
python3 -m swg_test_studio compose --slots beta delta < runs.json > queue.json
python3 -m swg_test_studio character-setup --file queue.json
python3 -m swg_test_studio gameplay-fixtures --file queue.json
```

Supply an array of runs in `runs.json`. Choose aliases for your approved
profiles. Each run has its own local ID. Here is one example of the format.

```json
[{
  "id": "handoff",
  "suite": "trade_gift",
  "bindings": {"first": "beta", "second": "delta"},
  "characters": {
    "first": {"level": 12, "species": "bothan", "profession": "officer", "sex": "female"},
    "second": {"level": 71, "species": "human", "profession": "medic", "sex": "male"}
  }
}]
```

Use `--clients N` for the first N aliases instead. Typed actions require
explicit bindings. `trade_gift` includes a return step. Its private fixture
selects the item and requires consent, eligibility, visibility and return
capacity. Existing action and server approvals still apply.

Optional `characters` covers every role. Each accepts an integer
`level` from 1 to 90 and/or game keys for `species` and `profession`.
Use `character-setup` only for queues with these requirements and explicit
bindings. It exports a preview. For actual setup use `create-characters` below. Record actual profile IDs, observed values and evidence
digests in the private fixture's `observations`. Studio checks their consistency
before admission. The tester verifies the underlying evidence in game.
Keep filled fixtures private and regenerate approvals for changed drafts.

## Use an existing registered character

For a shared tester with an existing profile, use the same identity for
both sessions. Keep the private profile, authorization and login handoff
inside the approved host. The following is the Node login interface in
the source distribution.

```js
import {load, loginRegistered} from './disposable/fresh_create.mjs'
const client = await load(library)
const session = await loginRegistered(
  {profile, role, expires, previous}, client, {catalog, current, signal})
```

The caller supplies the registered profile (username, characterId, scene),
role, Unix expiry in seconds and matching character catalog. The synchronous
`current` callback must validate the original assignment, generation, slot,
profile, ownership and permission for this login. It is called again with
the exact station, galaxy, name and body. Refuse any mismatch. The client
consumes the original login snapshot once. Give `session.handoff` only to
the same authorized World client, forward incoming packets to
`session.observation.raw` from scene start, and close the reader at exit.

On first login omit `previous`. On a separately authorized reconnect supply
the original `session.binding` plus the saved numeric `level` and `roadmap`.
The new roster and World must independently match. A missing account binding
or character stops this path. Never fall back to new enrollment or select a
different actor. This adapter verifies identity and World fields only. Server
setup and checks for skills, faction, rank and inventory require a separately
approved operator. For a newly approved enrollment only, `takeEnrollment`
can consume the original receipt and its exact live authorization callback
once before attaching the World observer.

## Create dedicated characters

Use a prepared **Stage 5 Docker fixture** on Linux, WSL or macOS. Set `server_checkout`
in the environment JSON to the matching source tree with both `src` and
`dsrc`. Choose an unused lower-case registry name (3–16 letters) per role
in `bindings`, for example `{"first":"left","second":"right"}`. Inspect
available options without connecting to the game.

```sh
python3 -m swg_test_studio character-options --source "$SERVER_CHECKOUT"
```

To create one character, choose its role and settings directly.

```sh
python3 -m swg_test_studio create-characters --environment fixture.json \
  --role first --species twilek --sex female --profession medic --level 36
```

Alternatively, create every role from one queue entry. This command reads
only the character requirements and role names. It never runs the suite.

```sh
python3 -m swg_test_studio create-characters --environment fixture.json \
  --file queue.json --run handoff
```

Each role needs level, species and profession. Sex defaults to male. Use the
listed game keys, including `force_sensitive` (alias `jedi`) and the specific
trader specializations. Account expansion restrictions still apply. Studio
checks the entire requested roster and the eight-registry fixture limit
before starting. It creates one ordinary dedicated character at a time,
checks the creation receipt, applies the profession's progression on the
server without bonus items, logs out and verifies the saved character in a
second session. Only a verified role emits `character_saved`. Its registry
can be used by later Stage 5 suites. If a step fails, preserve any registries
already created and inspect the private `protocol-driver` results. There is
no automatic retry, deletion or overwrite.

**Fixture build requirements.** Rebuild the ELF64 peer from
`devtools/zones/protocol_driver64.cpp` and regenerate its matching
`.build.json` with the server's driver builder. Build the fixture console
from `devtools/zones/build_protocol_bot_console.py`. Compile
`devtools/zones/fixtures/studio_character.java` against the matching game
scripts and include `script/fixture/studio_character.class` in the fixture's
`classes` overlay. Use the normal fixture startup to load the helper. The
driver checks the console version and running helper bytes before creation.
This command makes no deployment changes. Shared-board sessions and the Mac
Node backend use separate identities and cannot import Stage 5 characters.

## Direct character preparation from Node or the CLI

The Mac Node API calls the same Studio fixture provider as the CLI. It
requires Python 3, Docker access to the prepared isolated project, and
the matching fixture helper and console (character-v2). The Linux peer runs
inside the game container. No terminal, menu interaction, XP grind, trading
or manual training is involved. The provider opens the fresh identity for
server-side setup and reconnects to verify persistence. It logs out before
handing back the registry. Use that registry on the same fixture.

```js
import {createCharacter} from './swg_test_studio/character_builder.mjs'

const saved = await createCharacter({role, settings}, {environment, workspace})
// Both paths are absolute. Bind saved.registry for the tester's later login.
```

Use the same settings keys in a role's `characters` entry. For individual
requests the equivalent CLI flags are shown below.

* `--profession` accepts a primary roadmap or a supplemental tree listed
  by `character-options`. A supplemental profession such as Politician
  grants its full skill sequence on a Commando base by default.
  `--base-profession` selects a different primary. Alternatively select
  the primary and add `--skill-tree`. Use `--through-skill` to stop at
  a particular skill in that tree.
* `--gcw-rank` accepts the rank name from the matched GCW data.
  `--faction imperial` or `--faction rebel` chooses the side. Without a
  faction the provider uses the matching side, preferring Imperial for
  shared titles. The server must accept membership. The provider checks
  the actual faction and current rank after reconnect.
* Repeat `--item` once per requested object, or use an `items` array.
  Supply server template paths ending in `.iff` under `object/tangible`,
  `object/weapon`, `object/armor` or `object/clothing`. Up to 32 objects
  can be placed directly into available inventory space. Studio verifies
  each saved object by identity, template and inventory parent.

The shared ordinary login service alone cannot perform fixture operations.
The setup provider never falls back to gameplay or changes a running server.
A failed setup can leave a partial registry. Preserve it for inspection.

## Inspect inventory and ships

For a read-only `inventory_menu` run bind `holder` and add an `inspection`
object with numeric `menu` (1–65534), `expected` (`enabled`, `disabled` or
`absent`) and `source_sha256`. Examine must be enabled. Supply the item key,
shared template, numeric template map, item ID and attribute checks in the
private fixture. Use the dedicated suites below for items with extra guards.

On the shared board, single-client protocol plans may specify
`"inspection": "city"` or `"inspection": "ship"` with a supported scene
and approved slot. Terminal inspection also needs the `ship_terminal`
resource and retains the verified terminal model. For passive ship observation
you can provide `ship_templates` mapping `device`, `hull`, `packed` or `reward`
to distinct shared ship templates. This produces `ship_templates` observations
without granting terminal interaction. Existing scoped procedures retain their original limits.

For the coordinated local QA queue, see [Automatic test characters](DISPOSABLE.md).
W1 assigns the original request. The named tester provisions a new ordinary
character and runs the focused test on the one accepted server. This route
requires the matching isolated QA build.

Choose **Decorate…** in the desktop app or run `python swg-tests.py decorate gui`
to open the sample workshop. [Design rooms and reuse assemblies](docs/decorating.md)
covers measured catalogs, floor plans, height inspection, grouped copies, material
lists and checks for room boundaries and reserved areas. These tools work offline.

Version 0.2 adds a focused record-to-test compiler and connected-session replay
for Tansaari/Gamma shuttle confirmations and cancellations. Recorded terminal
requests, offered dialogs, matching callbacks and authored arrivals become a
typed journey, using fresh runtime target/page identities during replay. Users
review the captured expectations before approving a draft. Unsupported actions
remain blocked. The Ord action sequence adds launch, landing and two-role
groups. General movement, flight paths, other terminals and larger groups remain
open. On November 8, 2026, automated live capture,
explicit clip export and replay passed for cancellation and both shuttle
directions. A connected-session round trip also passed. Human Windows-client
recording and visual acceptance remain pending.

## Web clients and ticket coordination

**Library → Web clients** opens the [web fleet planner](docs/WEB-FLEET.md).
Rehearse offline, run isolated login checks on approved workers or inspect
an existing web report under **Run & Results**. Opening a plan starts no
clients. Login probes measure responsiveness. For authenticated tests,
import [game observations](docs/WEB-WORLD.md) or
[view coverage](docs/WEB-COVERAGE.md) from a trusted recorder.
Use the [operations guide](docs/WEB-FLEET-OPERATIONS.md) to measure
overlapping actions and verified cases per minute, diagnose delays and
compare changes under the same quality checks. [Preview ready cases](docs/WEB-QUEUE.md)
for each free input surface and [check chat drafts](docs/WEB-DRAFTS.md)
against the frozen plan when frames advance slowly.

The [Jira workflow](docs/TICKET-WORKFLOW.md) records ownership, publication
and test evidence. Assign the ticket and confirm **In Progress** before
starting. For review, use `ticket-workflow template --review`. Once the
implementation is complete, commit, push and verify the remote revision.
Link it in Jira, report the in-game result (`untested`, `partial`, `failed`
or `passed`) and leave the ticket **In Progress**. Teams requiring a full
game pass before publication can use the original tested workflow. Studio
keeps a local ledger. The operator makes all Jira and Git changes.

These tools preserve [named worker assignments](PULL.md). A fleet reservation
cannot authorize work on the shared service. The shared board environment
blocks independent launches. Keep reports and ledgers outside its directory.

## Shared investigation workflow

The optional [single-item SWG-738 procedure](SWG738.md) includes a test-only source renderer and a one-session Node observer. Only the assigned tester can start the scoped client after approval. The observer reads the exact receipted item and waits through verified removal. It cannot issue or remove an item, install code or start the service.

Use [named worker assignments](PULL.md) for the persistent shared SWG service. W1 coordinates and sends each named tester a specific case. Only the assigned tester runs it. The queue records each result, clean release, manager review and addressed return. W1 communicates each result and may advance eligible work immediately upon collection. Requester acknowledgement is optional. Use the local CLI in a shell configured for that board. The desktop and automatic server lifecycle below are for independent Studio projects. Never use them to start another service for a board case.

## Start

Python 3.10+ is required. The desktop also needs Tk (included with standard
Windows Python; Linux distributions may package `python3-tk` separately). No
third-party Python runtime dependencies or HTTP listener are used.

From this repository:

```powershell
python swg-tests.py gui
python swg-tests.py list
python swg-tests.py validate gamma_shuttle
```

The root `swg-tests.ps1` forwards the same arguments. Optional installation:

```text
python -m pip install -e .
swg-tests gui
```

For an offline source application bundle, run
`python build_release.py --output dist/swg-test-studio-0.2.0.zip`, extract it,
then use `python swg-tests.py gui`. This requires Python/Tk, not a separate game
client modification. Wheel packaging requires the normal `setuptools` and
`wheel` build dependencies; it was not validated on the initial host because
Windows lacked `wheel` and the WSL Python lacked `pip`.

Start in **Library**. Select an example to see what it checks and which
characters it needs. **Open** and **Validate** work offline. **Copy example**
creates an editable saved test. Use **Help** for the workflow and **Set up
environment** when you are ready to preview, run or record.

## Reusable regression collections

A collection is one versioned JSON file holding multiple complete suites. Use
**Library → Import JSON** to open it, then **Save collection as** to make your
own copy. Search by title or ID. Open a suite to edit it, or choose **New test**
to add a draft. Review the draft and click **Save** to add it to the open
collection. You can also import an individual test or record a draft and save
it into the collection. **Export test** writes the current suite to a separate
JSON file.

The full SWG regression collection ships with Studio at
`swg_test_studio/collections/swg-regression-collection.json`. It includes Studio
examples and exact copies of the original saved driver manifests. Studio runs
the Studio entries. Driver entries can be inspected, edited and exported in
their original format for the server harness. Their backend validation,
fixture requirements and authorization remain with the server harness.
Opening a collection runs nothing.

Use the same collection in CI. Run a Studio suite by ID with the environment
for that job's isolated fixture.

```bash
python3 swg-tests.py --collection swg-regression-collection.json list
python3 swg-tests.py --collection swg-regression-collection.json validate ord_round_trip
python3 swg-tests.py --collection swg-regression-collection.json run ord_round_trip --environment environment.json
```

To take a fresh baseline snapshot, export to a new filename. Keep any edited
collections in version control and bring forward your additions separately.

```bash
python3 swg-tests.py export-regression --server-checkout /path/to/whitengold --output swg-regression-new.json
```

## Organize and run groups

In **Library**, use **New group** and drag tests onto group rows. Open or
collapse a group with its disclosure arrow. Drop a test onto **Ungrouped**
to take it out of a group. Removing a group returns its tests to Ungrouped.
Groups are stored in the open collection or in the local Library workspace.

Right-click a test in **Library**, or focus it and press **Shift+F10**, to open
its actions. **Run this test** and **Preview run** use that saved test without
changing the editor or the checked tests. Use the same menu to open, validate,
export, or move the test to a group. **Remove from Studio** hides the test
without deleting its file. Turn on **Show removed tests** to restore it.

Click a checkbox in the **Run** column to check a whole group or an
individual test. A partially checked group shows a mixed checkbox. You can
check tests across multiple groups and use **Run selected** to run exactly
that selection. Server tests still use the original SWG server tools.

By default, selected Studio tests share one Docker server startup and run in Library
order. **Run & Results** shows elapsed time and completed tests. The Library
shows a spinner for the active test, a green check on pass, and a red X on
failure. The run retains combined and per-test reports.

For a failed test, right-click it in **Library** and choose **View latest
result**. From **Run & Results**, select a run and click **View test
results**. The viewer opens on the first failed step and shows its reason,
log, and file location. Tests with recorded shuttle, launch, landing, or
group actions also identify the failed action when the run captured it.
**Open saved report** can reopen a `result.json` or `batch-result.json`
from an earlier run. Keep the report alongside its logs.

The same selection can be called from CI by listing the test IDs:

```bash
python3 swg-tests.py --collection swg-regression-collection.json run-selected \
  --suite login_relogin --suite ord_round_trip --environment environment.json
```

## Coordinate protocol clients on one test galaxy

In **Library**, select one prepared server, check the gameplay tests, enable
**Coordinate checked tests on one server**, choose the client count and click
**Run selected**. The same option is available on the CLI.

```bash
python3 swg-tests.py run-selected --coordinate --test-server swg-cold-test-0123abcd \
  --suite login_relogin --suite gamma_shuttle
```

Studio uses **four** protocol clients by default. Use `--coordinate 2` for two.
Each slot uses one of the first 1–10 bindings in the registered environment, in
file order. Give each a distinct retained registry with an existing account,
character, player ID and station ID. For example, set the environment's
`bindings` to `{"alpha":"first","beta":"second","gamma":"third","delta":"fourth"}`
using your own registry keys. Studio checks the requested roster before
startup and refuses an incomplete or aliased pool. It never creates accounts
or silently reduces the pool. Managed selections share one startup and
shutdown. The existing **Keep test server running** option applies.

For explicit assignments, dependencies or repeated suites, save a queue
alongside an environment file for an **already running** server. Select
**Preview queue** or **Run queue** in **Run & Results**, or use the CLI.

```bash
python3 swg-tests.py queue-template > queue.json
python3 swg-tests.py plan-queue --file queue.json
python3 swg-tests.py run-queue --file queue.json
```

The preview checks the suite definitions, queue and profile offline. The run
also verifies the actual fixture, registry identities and driver. A queue can
name the exact clients instead of specifying a count.

```json
{
  "schema_version": 1,
  "environment": "environment.json",
  "clients": [
    {"id": "alpha", "kind": "protocol", "roles": ["actor", "pilot"]},
    {"id": "beta"}, {"id": "gamma"}, {"id": "delta"}
  ],
  "runs": [
    {"id": "login", "suite": "login_relogin", "bindings": {"actor": "alpha"}},
    {"id": "shuttle", "suite": "gamma_shuttle", "resources": ["station_terminal"]},
    {"id": "repeat", "suite": "login_relogin", "depends_on": ["login"],
     "bindings": {"actor": "alpha"}},
    {"id": "alone", "suite": "login_relogin", "exclusive": true}
  ]
}
```

- Each submission is one finite queue of up to 64 entries. The first
  compatible waiting suite takes free clients for all its roles together.
  Client `roles` restricts eligibility. Omit it for unrestricted roles.
  Run `bindings` pins specific roles to slot IDs. Use pins for tests that
  require a particular saved location, ship or prior character state.
- Dependencies reference earlier run IDs and require a pass. Runs sharing a
  resource ID cannot overlap. Ord flight uses `ord_space` automatically.
  Affinity scenarios, `exclusive: true`, and the resource IDs `deployment`,
  `restart`, `db_reset` and `global_event` drain earlier runs and block
  later ones. These labels only constrain scheduling. They never execute
  management commands. Keep external world changes outside the queue.
- One coordinator holds the checkout management lock and project lock
  through server cleanup. Only its assigned replay processes inherit those
  locks. Ordinary runs, recording and management cannot join it. An active
  recording blocks replay. Use ordinary runs for creation and unit suites.
  Action sequences and ship/group scenarios still require the driver's
  reviewed preservation fixture. The coordinator checks this before startup.
- Each suite gets a private workspace, bound environment and JSON/JUnit
  reports under `batches/<operation>/<run-id>/`. The driver creates separate
  sessions, configurations and peer logs for each actor. See `queue.json`
  for the plan and `batch-result.json` for role assignments and outcomes.
  A slot becomes available after the whole suite exits with verified cleanup.
  Failed dependencies are skipped. Unverified cleanup stops dispatch.
- **Cancel queue**, Ctrl+C or SIGTERM stops new assignments. Active suites
  finish and clean up before the CLI returns 130. On Windows, use the
  desktop button to cancel through the shared evidence directory.
- Windows dispatches ordinary protocol replay to WSL. This queue rejects
  graphical clients. The separate [action queue](ACTION_TESTS.md) can
  reserve an approved graphical surface alongside local protocol actors.
  Protocol results never establish visual acceptance.

## Client allocation

Each tester accepts one named assignment. Read-only file preparation and authorized service work use zero playing clients. Use one client by default. Reserve and release two together only if the request describes their interaction and explains why one or sequential players cannot establish the result. Never duplicate a pair. Independent compatible requests can overlap. Sequential actors share one playing slot and require verified release before switching.

W1 registers, assigns and reviews work without operating the environment. The shared queue protects the generation, setup, actors, items, client files and input devices until verified cleanup. The driver verifies private identity conflicts under the same durable lease. Dirty or abandoned members remain protected. A released tester can start another assignment while peers continue. The single approved service stays running even when idle. Only approved drained maintenance can update it. Separate Stage 5 suites keep their original role and server protection.

## Local parity Node checks on macOS

The CLI has a separate opt-in backend for a single, already running, isolated
`swg` realm. It supports passive observations, explicitly approved menu and
Examine requests, and ordinary login and logout. The separate opt-in
[typed action workflow](ACTION_TESTS.md) adds reversible trade, equipment,
bounded duel and scoped rendering checks. No account creation, deployment,
server control, travel or arbitrary command support. The normal
Studio queue, Docker and Stage 5 checks are unchanged.

1. Preview one named slot at a time. The default is alpha. Use two named
   slots with `--visibility` only when an investigation needs both members.
   These commands prepare plans offline. Execute just the applicable plan.

   ```sh
   python3 swg-tests.py node-template --slot kappa > check.json
   python3 swg-tests.py plan-node --file check.json
   python3 swg-tests.py node-template --visibility --slot alpha --slot beta > pair.json
   python3 swg-tests.py plan-node --file pair.json
   ```

   A later queue takes `"clients": ["kappa"]` for one named client, a
   distinct list for any subset, or an integer 1–10 for a prefix of
   alpha, beta, gamma, delta, epsilon, zeta, eta, theta, iota, kappa.
   Four is the default pool size. No other profiles need to log in.
   The original fixed four-client diagnostic manifests remain readable.
   Do not expand that diagnostic or use it as a routine admission step.

2. Follow [the worker checklist](PULL.md#live-test-types) first. Accept
   and start the assigned procedure, verify the service and submit the
   fresh observation. Export SWG_PULL_ID, SWG_PULL_ATTEMPT, SWG_PULL_BOARD,
   SWG_PULL_ACTOR and SWG_PULL_KEY_FILE in the supervisor and evidence
   shells. Only the named tester may execute or confirm a release.
   W2 in the sample represents the actual assigned worker. The exclusive
   flag asserts exclusive ownership of the allocated resources.
   The common lease at `/private/tmp/swg-studio-node-swg-44453.lease`
   requires compatible members of this exact board, driver and generation.
   Preserve legacy exclusions. Never delete a dirty lease.

3. Use Node v24.4.0 on PATH and the exact swg-web-client source pinned in
   `swg_test_studio/parity_modules.json`. No shared files are edited.
   Use a private, operator-owned 0700 folder (`$PRIVATE`) outside the
   checkout and shared evidence. Supply distinct 0600 regular files
   named after the selected slots (for example `kappa.json`) for
   previously enrolled disposable one-character accounts. The three keys
   are `username` (ASCII letters, digits, underscores or hyphens),
   `characterId` (positive decimal string) and `scene` (such as
   `tatooine` for `terrain/tatooine.trn`). Verify distinct station bindings
   privately. No passwords, tokens or registration data go in a queue.
   The operator alone can corroborate station ownership and server identity.

4. In that folder create a fresh 0600 permit for this exact plan. Replace
   both hashes, the absolute source directory and the expiry (Unix seconds,
   at most one hour ahead). Set the flags only after the checks above.
   Studio consumes each permit path once. Keep the private folder and its
   evidence on the operator's machine.

   ```json
   {
     "operator": "W2", "exclusive": true, "dedicated": true,
     "expires": 0, "server_sha256": "actual loaded server SHA-256",
     "queue_sha256": "queue_sha256 from plan-node",
     "web_client": "/absolute/path/to/swg-web-client"
   }
   ```

   ```sh
   python3 swg-tests.py --workspace "$PRIVATE/evidence" run-node \
     --file check.json --permit "$PRIVATE/window.json"
   ```

   Each process receives its own settings by private pipe in a new session
   directory. Login is fixed to 127.0.0.1:44453. The game port must be 44463
   or 44464 on the same host. The worker checks the selected character,
   phase order, scene, valid position and positive object count. In memory,
   it observes the pinned GamePeer's ordinary clock requests and accepted
   replies. It sends no additional packets for measurement. For a pair the supervisor
   requires distinct sockets, a common measured interval, mutual sight
   at two samples and independent clean release for each role.

5. The Node worker logs out and exits automatically. The supervisor retires
   only the matching membership. Finish any actual item, trade, input or
   world changes in the assigned scope. Judge the ticket from its stated
   behavior. No separate save or unload confirmation is required.
   Require a successful admission, a private `admitted-<slot>.json`
   receipt for each named slot and a released
   lease before using the receipt. Ctrl+C or a batch `cancel`
   file stops dispatch and drains owned peers. Unverified cleanup retains
   the lease. Review private per-attempt events and aggregate JSON and JUnit
   in the reported batch folder. Share only sanitized summaries.

For later approved observations change `mode` to `observe` and supply one
explicitly bound run with suite `observe`. Standard queue IDs, actor bindings,
dependencies, resources and exclusive barriers apply. A fresh permit and
a current `admissions` mapping from slot name to each 32-hex admission
operation ID are required. Bind only the selected profiles, identical
worker generation, loaded server and server process lifetime. The earliest
included deadline applies. An admission attempt invalidates previous proof
for the selected slots even on failure. A failed slot cannot supply proof
for an unrelated job. Retain all eligible work in the same queue.

### Paired and inventory checks

Both sides of a pair need the **same** admission operation. Two single
receipts cannot prove visibility. Check actual exterior positions, scene
and distance within 6 m. A new single admission breaks that pair binding.
A missing admission skips the affected jobs and their dependents.

Prepare a **new** gameplay queue and permit after the first window has
fully released. No game or desktop process is created by these commands.

```sh
python3 swg-tests.py gameplay-template > jobs.json
# Edit jobs.json down to the authorized steps. Use one explicitly bound run per assignment.
python3 swg-tests.py plan-node --file jobs.json
(umask 077; set -C; python3 swg-tests.py gameplay-fixtures --file jobs.json > "$PRIVATE/fixtures.json")
```

For a single reciprocal check use the following queue.

```json
{
  "schema_version": 1, "backend": "local-parity-node", "mode": "gameplay",
  "clients": ["alpha", "beta"],
  "runs": [
    {"id": "first_pair", "suite": "peer_menu", "bindings": {"first": "alpha", "second": "beta"}}
  ]
}
```

The manifest starts **unapproved**. The tester fills each approved job with the
actual server SHA-256, scene, private evidence SHA-256, slot and character ID
for each role. Verify the identities, eligibility, authoritative setup and
loaded versions in that evidence before setting `approved` true. Leave the
generated suite and source pin unchanged. Keep these details private.
Missing jobs and unapproved fixtures are skipped. All-skipped plans refuse
execution. Add `fixtures_sha256`, the SHA-256 of the exact file bytes, to
a fresh permit bound to this queue. Add
`"admissions": {"alpha":"<operation>", "beta":"<operation>"}` with the
two matching private operation IDs from the same pair admission.
Keep the old `visibility_operation` field only for the historical four-slot
workflow. Do not mix both forms. Check the resulting
eligibility table before execution.

```sh
python3 swg-tests.py plan-node --file jobs.json --permit "$PRIVATE/game.json"
python3 swg-tests.py --workspace "$PRIVATE/evidence" run-node \
  --file jobs.json --permit "$PRIVATE/game.json"
```

Each role has its own process, evidence folder and result. The pair remains
reserved together until both clients exit and scoped changes are complete.
Each role checks the current target and partner before
any request. A failed control write revokes further sends by its team. A changing lifetime, scene, ownership or distance invalidates
the observation. One fresh server menu with matching target and sequence is
required. A client default, translated label or timeout is insufficient.
Independent jobs do not wait for another pair before sending or releasing.
When two peer checks overlap, `pair-overlap.json` records the intersection
of the measured intervals. It cannot establish simultaneous responses.

| Suite | Allowed observation | Tester prerequisite |
| --- | --- | --- |
| `inventory_menu` | Read the selected radial and Examine attributes | Approved inventory object, source digest and positive attribute anchor |
| `peer_menu` | One reciprocal type 7 Examine offer per direction | Same verified visible pair, dedicated disposable identities |
| `bandolier_pair`, `bandolier_fresh`, `bandolier_saved` | type 157 and restriction flags | Two distinct empty Life Day bandoliers, fresh and retained controls, approved item table and removal script |
| `deed_pair`, `deed_fresh`, `deed_saved` | type 157 and restriction flags | Matching compiled YT-2400 deed and a separate saved restricted control |
| `scout_inventory` | pending bio-link and No Trade on one reward | Approved table and eligible Imperial quest recipient |
| `banner_place_menu` | type 111 and specified item attributes | Approved banner in the eligible mayor's inventory and reserved city |

Use the single-owner fresh and saved controls independently. The older
paired comparison templates are available for offline planning. A passive
witness cannot justify a second client on the shared board. The driver
rejects those two paired inventory templates there. Reciprocal Examine
requires two visible players and an explicitly justified interaction.

For each entry under a member's `controls`, use the matching logical `key`
and shared `template` from the plan's `items` map. Verify independent
acquisition and loaded artifacts before approval. The six Scout choices
exclude the unchanged left bicep. A builder-prelinked item is ineligible.
For a fresh deed verify the disposable hull, device and ordinary Pack chain.
Require `empty: true` on both bandoliers. For a banner require authoritative
`city_id: 0`, `unplaced: true`, `buildable: true` and the mayor's actual
inventory. A menu request on a placed banner can cause automatic recovery.
Never request one from a placed, unknown or unverified object.

The tester also supplies the exact held `itemId`
and `templates` mapping any numeric template CRCs on the containment path
(including player and inventory) to verified names. A fresh, complete path
through the actor's inventory is required. Use `checks` with exact raw
`{"key":"no_trade","value":""}` or `{"key":"no_trade","absent":true}`
pairs as appropriate. Retain required assertions, and include at least one
independently established positive anchor per item. Never assume an attribute
value from a different control. The one outstanding attribute request
accepts only fresh raw rows for that target. There is no wire sequence for
these rows. Duplicates, earlier unsolicited rows and ambiguous lifetimes
invalidate the check. Item identifiers become anonymous scheduling claims.
Use named resources for any additional shared fixture and exclusive barriers
for incompatible world changes. Recheck eligibility on each new window.

Neither offer nor Examine results certify trade, selection, equipment,
placement, relog persistence or a visible label. The pinned library lacks
typed trade and equip actions. Its menu selector supports only types 21 and
26. Studio sends neither. Device Launch, rendered pilot motion and all
Windows checks stay with the assigned tester. Menu checks do
not enable mutation. Use the explicit [action queue](ACTION_TESTS.md)
for Studio's typed extensions and offline window-only image review.

```sh
python3 swg-tests.py actions-template > actions.json
python3 swg-tests.py plan-node --file actions.json
python3 swg-tests.py gameplay-fixtures --file actions.json
```

### Offline capture review

`python3 swg-tests.py review-capture` accepts a single UTF-8 JSON object on
standard input (maximum 1 MiB). Feed it from the approved private evidence
normalizer. Never include raw logs or store decoded dialogue. It prints
only an offline classification and returns zero for `match` or `crossed`.
No client starts, slot is released or ticket is graded. The tester must establish
provenance, authorization, full coverage, common attempt and build externally.
The tool checks consistency and does not authenticate the stream.

Supply exactly `family`, `attempt` (opaque alias), `build` (actual server
SHA-256), `evidence_sha256` (private source evidence), `complete` (boolean)
and `data`. Never supply inferred bindings, timestamps or missing values.
Node 24 is needed for the last three readers. Synthetic input examples are
included in the named tests.

* `contact-idle` or `contact-active` uses `tests/test_capture.py::sample`.
  `data` contains separate one-event `pilot` and `target` arrays, one
  authoritative `impact`, `server` callback/queue/first-drain evidence,
  and `cleanup` with five ordered records for each role. Use the same
  attempt, hull, shooter, defender, weapon, projectile and unique mapping
  between original and observer stamps. Bound clock offsets in microseconds
  relative to the same window of up to four seconds. Use the authorized
  sky67i build. Supply `authorities` with `pilot` and `target` independently
  bound to the respective authoritative process lifetime tokens used by
  their cleanup rows. Also bind `authorities.drain` to the observed `pid`
  and `authority` of the target's first drain. A callback on the defender does not establish the
  pilot's authority. Never infer a token from a numeric PID. Server handoffs, ambiguous joins or incomplete releases
  preclude a match. A proven forwarded drain is recorded separately. A relay,
  close timing or a later HP snapshot cannot establish application.
* `communication` uses `{recipient, holocron, messages}` as in `tests/comm.test.mjs`.
  Both IDs are decimal strings. Feed ordered reassembled Comm game messages
  as lowercase hex in memory from the single addressed activation. Require
  the recipient session independently. Check the exact source and participants,
  two Chronicles flags, ordered Veers and Ghost appearance CRCs and authored
  literals. UI portraits and chat require separate Windows observations.
* `outpost` uses an authoritative Endor snapshot, header then all relevant
  mobile records per `tests/outpost.test.mjs`. Compare registry-specific
  marker, owner, profile, template, level and life state for the exact trio.
  Preserve provenance of the visitor-first test layout separately.
* `crossing` takes `{gate, samples}` per `tests/motion.test.mjs`. Bind one
  actor, lifetime, session and common frame. Only an uninterrupted horizontal
  corridor crossing is measured. A change of parent is invalid. Room-to-hall
  portal passage still requires independent transforms or continuous visuals.

## Run independent suites and batches

From **Library** or **Edit**, submit another run while a test is active. Studio
starts compatible runs immediately and queues tests that share a Docker test
server or source checkout. A driver unit test can run alongside gameplay
because it uses no characters. For independent parallel gameplay, choose a different
source checkout and its own prepared Docker test server before submitting.
Studio retains the source, server, and test selection from each submission.
Use the **Run** selector in **Run & Results** to see each run’s progress and
reports separately. The desktop starts up to eight operations at a time.
Desktop evidence is grouped under `desktop-runs/` in the Studio workspace.
In **Library**, each test’s **Result** column shows its spinner, green check,
or red X. Click a group’s disclosure arrow or double-click its name to expand
or collapse it.

In **Run & Results**, select **Save batch template**, fill in each run's suite
ID and environment filename, then choose **Preview batch** or **Run batch**.
Select your collection first when the suites are stored there. Each profile
path can be relative to the batch file or an absolute Linux path.

```bash
python3 swg-tests.py batch-template > batch.json
python3 swg-tests.py --collection swg-regression-collection.json plan-batch --file batch.json --jobs 2
python3 swg-tests.py --workspace "$RUNNER_TEMP/studio" --collection swg-regression-collection.json run-batch --file batch.json --jobs 2
```

The limit is 1–8 workers and the CLI defaults to one. Suites sharing a server
checkout or a fixture project run in file order. A failure is reported while
the remaining suites are still run. In this batch mode, overlap requires separate prepared
fixture projects and independent server checkouts. For GitHub Actions, a
matrix with one isolated runner and fixture per shard also provides
parallelism while retaining the existing management lock on each runner.

Batch output is under the workspace's `batches/<operation>/` directory.
Archive `batch-result.json`, `batch-junit.xml` and each suite's JSON, JUnit and
logs from there. A failed suite makes the batch exit nonzero. Driver-only
manifests remain in the original harness.

## Set up the desktop app

Install and start Docker. On Windows, enable Docker Desktop's integration
with the WSL distribution used by Studio (`Ubuntu-24.04` by default).

1. Click **Choose source folder** and select the WhiteNGold server checkout or
   its `src` folder. Studio remembers it and finds verified Docker test servers.
   Studio loads its pinned tools directly from its own `devtools/`.
2. Click **Find or start test server** to refresh the list. If no verified
   server is running, Studio starts one prepared server and leaves it
   available for testing. Select another verified server if needed.
   Studio picks prepared test characters for the selected test.
3. Click **Preview run** or **Run**. If Studio starts a stopped server, it
   stops its game containers when the run finishes, unless **Keep test server
   running** is selected. A server that was already running is reused.

You can create and validate tests offline. **Remove from Studio** hides a test
in the current workspace and preserves the file. Turn on **Show removed tests**
to restore it. **Server test** identifies a test for the original SWG test tools.

### Pinned server tools

Studio's repository and source ZIP include the WhiteNGold runners, their
dependencies and the test recipes Studio uses. Studio resolves these files
from its own `devtools/` directory, including when the selected server checkout
has a different tools version. Choose the matching server checkout for its
native source, authored data and local release and fixture records. Live runs
also need the matched ELF64 protocol peer and an isolated prepared Docker server.

`devtools/studio-tools.json` records the WhiteNGold base revision and each
bundled file's SHA-256. The fixture contracts retain the upstream producer
hashes for the modules adapted to separate tool and server paths. Run reports
record the actual bundled bytes alongside the server source evidence.

### Prepare a Docker test server

The existing SWG server build and staging tools produce the matching
64-bit binaries, Docker game roles and an isolated database copy. Connect a
prepared test server to its source checkout once, using a private runner
profile that lists only the test characters available for Studio.

```bash
python3 swg-tests.py register-test-server --environment /path/to/private-profile.json
```

Studio stores that registration in the checkout's local logs and verifies
the Docker container identities and image pins before presenting the server.
A source folder alone does not provide the server's native build dependencies,
game data or database preparation. This release starts or reuses prepared
server containers. See the server checkout's `docs/protocol-driver64.md`
for its build and test-server preparation.

### CLI and GitHub Actions

Studio CI builds the app in a temporary Docker image, runs its component
tests, and uploads the build log, test log and result. It can run on pull
requests or from **Actions → Studio CI → Run workflow**. Run the same check locally:

```bash
python3 swg-tests.py docker-check
```

For live gameplay in CI, use an isolated Linux runner with a prepared SWG test
server. The explicit environment input for `plan`, `run` and batch commands
continues to work. It contains paths and test character bindings.

```text
python swg-tests.py environment-template
```

Save and edit the output as a private `environment.json`. Set `server_checkout`,
`folder` and `binary` to absolute **Linux/WSL** paths. Bind suite roles to existing
dedicated registries. The fixture must satisfy the original driver's schema,
labels, runtime, image, identity, authentication and provenance checks. An
environment file contains paths/bindings, never passwords or authentication tokens.

```powershell
python swg-tests.py plan gamma_shuttle --environment environment.json
python swg-tests.py run gamma_shuttle --environment environment.json
```

Windows live operations dispatch to WSL through argument arrays, using the
`SWG_WSL_DISTRO` environment variable or `Ubuntu-24.04`. The application source or
installed pure-Python package must be visible through WSL's mounted filesystem.
The GUI uses these same CLI services in a background process.

Run output retains the original driver logs/receipts plus application and server
source hashes, the exact suite and compiled execution manifest, JSON and JUnit.
Failure stops subsequent cases. Cleanup and full-unload assertions remain
owned by the original driver. Studio removes its exact temporary app check
image after the tests. The test-server controls operate on verified existing
containers and preserve their database volume.

Default local storage is `%LOCALAPPDATA%/SWGTestStudio` on Windows and
`$XDG_STATE_HOME/SWGTestStudio` (normally `~/.local/state/SWGTestStudio`) on Linux.
Set `--workspace PATH` before the command to use a different location. Recordings,
user suites, run evidence and the local operation lock live there. Keep run logs
private: inherited server diagnostics can contain sensitive fields.

## Bundled examples

| Test | Prerequisites and behavior |
| --- | --- |
| `login_relogin` | Existing dedicated character; two complete login/logout/save lifecycles |
| `create_character` | Explicit dedicated creation; respects existing eight-registry budget; separate lifecycle from travel |
| `gamma_shuttle` | Actor prepared at Tansaari; explicit terminal-proximity setup; original menus/dialogs, Gamma and correct return hangar |
| `ord_round_trip` | Portable sequence from the accepted live recording of Ord launch and landing |
| `ord_group_sequence` | Editable typed sequence for two solo Tansaari actors: form a group, promote, launch, land and disband |
| `ship_and_group` | Two prepared station actors, required original ships/pilot fixture; normal launch, landing and group journey |
| `group_disband` | Three retained roles and the existing reviewed linked Rryatt/Ord fixture; disband, solo behavior and new-group affinity |
| `driver_guards` | Existing driver's unit regressions; no live game actions |
| `terminal_journey` | Connected-session Gamma round trip with fresh terminal/dialog resolution, exact authored rooms and full logout/save |
| `shuttle_recorded_cases` | Three portable cases derived from accepted live recording: cancel, travel to Gamma, return to the correct station hangar; each has its own setup/login/logout/save lifecycle |

Roles used by each example must be present in the environment. At most five
distinct actors execute. Saved-suite adapters expose an explicit ordinary-action
allowlist; they do not expose historical deliberate-fault suites.

Each `session` is a **complete login/action/logout/save lifecycle**. A `journey`
keeps one existing dedicated actor connected for 1–16 typed terminal actions,
then proves normal logout, full unload and its saved point. `saved_suite`
reuses a reviewed existing scenario. Expectations such as `expect_scene` and
`expect_family` are typed options. Unknown fields, executable commands and stale
dialog IDs are rejected. Examples demonstrate format/semantics; validation is
not fresh live acceptance.

## Recording normal gameplay

Server integration lives in the SWG server repository:
`devtools/teststudio_server/README.md` and the `TestStudioRecorder` / capture
headers under `serverGame`. A matched native build is required. Only an isolated
fixture with `GameServer.clientIsolationFixture=1`, its matching copied `WGC_`
schema and explicit `GameServer.testStudioRecorder=true` can collect events.
Record never changes configuration or starts/restarts services. The native flag
defaults to false; production role configuration must leave it false.

Prepare the isolated fixture with the explicit `--test-studio-recording` option
and its matching native contract. This supplies a dedicated writable
`/teststudio-capture` bind; the existing `/fixture` tools mount remains read-only.
Record checks the prepared profile, effective game-role flag and exact mount.
It accepts only exact registered non-god test character
name, actor ID and station ID. The recorder accepts one selected role, or two with the action-capture profile,
for 30–3600 seconds, with 4096 events/8 MiB bounds and visible incomplete-capture
errors. It records scene publication, menu requests, offered pages, movement
markers, command hashes/target IDs and validated SUI callbacks. It does not record passwords, tokens, arbitrary command
parameters, chat/mail, raw packets or arbitrary dialog text.

```powershell
python swg-tests.py record-start --environment environment.json --role actor
# Play normally with the dedicated character in the unchanged Windows client.
python swg-tests.py record-status --recording RECORDING_ID
python swg-tests.py record-stop --recording RECORDING_ID
python swg-tests.py record-draft --recording RECORDING_ID --id my_journey --title "My journey"
```

The Record view exposes the same controls and an event timeline. Stop removes
only this session's exact owned subscription and fences in-flight appenders;
subscriptions also expire. Expired subscriptions require explicit Stop before
another recording. Recordings persist across the character's zone changes and
logout/relogin while the subscription remains active. Recording does not grant
developer-command access or alter gameplay eligibility.
Start displays the dedicated test account and character to use in the normal
Windows client. Stop recording, log that character out and wait for full unload
before replay; Studio does not disconnect a human client to take over its actor.

Draft export refuses empty, corrupt, missing-sequence and overflow captures.
Complete supported shuttle interactions export as a `journey` containing
`radial_dialog` actions, source states and expected destination states. A new
`sui_presented` observation must precede its matching callback; confirmation
must have an observed arrival in the authored opposite-family entrance.
Cancel expects the same copy, cell and coordinates and waits for the server
callback to consume its pending dialog. Incomplete interactions, old capture
contracts, walking, unknown commands and unrelated dialogs stay unsupported.
Unsupported captures remain inspectable as observation drafts; approving a test
never makes observation-only steps executable.

You can choose completed actions from a longer recording using explicit clips.
In Record, enter inclusive sequence ranges such as `6:8, 16:21` from your own
timeline before Export draft. The CLI accepts repeated `--range FIRST:LAST`
options. Each clip becomes a separate journey case with declared start setup;
the original recording ID and selected ranges stay in the review metadata.
The full raw timeline remains available. Unsupported or incomplete interactions
inside a selected clip block approval, and corruption anywhere in the capture
blocks export. Blank selection uses the entire recording. Nothing is trimmed
automatically; starting a new recording clears the previous clip selection.

In Edit, review expectations, use **Approve reviewed expectations**, then Save,
Preview and Run. Approval cannot clear unresolved unsupported actions. Replay
resolves the unique current-copy terminal through the read-only fixture helper
and answers a newly offered matching dialog. Old target IDs, page IDs and
instance numbers never become executable selectors.

Generated journeys explicitly set `prepare_start=true`. Preview reports this
fixture setup: if needed, normal shuttle travel restores the recorded starting
family, then the existing fixture-only terminal-proximity setup positions the
actor. Setup is separate from measured actions. It requires an ungrouped, quiet
actor already in a supported public station family and never resets quest data.
Set `prepare_start=false` to require the actor's current saved source/proximity.
The `terminal_journey` example also declares `prepare_between_actions=true`:
Gamma's authored arrival is outside the return terminal's eight-metre interaction
range, so the existing fixture-only proximity setup is explicitly repeated.
This option defaults to false. It requires the expected source, solo membership
and no combat; it does not infer or replay walking.
Ordinary access, combat and ownership rules remain active on the server.
Same-world room transfers use the existing driver's loading-complete handshake
after the authored destination is observed, followed by independent native
settlement and protection-expiry checks. The matching server observes completed
loading and publishes granted public-cell placement before the scene. It retains
the original private/group access boundary.


The server fixture needs the new `terminal_metadata=2` helper, version-2 native
capture fields and `retained_peer` adapter. Old helpers are refused. Captures
retain their full raw history; 32 observation steps are only a draft preview.
Arbitrary gameplay replay remains pending.

## Ord travel and two-character groups

The matching server build records the original launch-terminal selection,
validated station landing response, resolved invitation and join, and
authoritative group changes. It also records applied local teleports. A move
without a matching supported initiating action stays in the timeline for review.

Bind two distinct dedicated roles and enter both names separated by a comma in
Record. The CLI accepts a repeated `--role`. Two-role recording requires the
action-capture fixture profile. Begin solo and include both invitation and join
in the same clip as the group's observed membership. A group action sequence can
also include leadership changes, dismissal, leaving and disbanding. A solo Ord
launch and landing sequence needs only one role.

Draft export checks the actual travel destination and group state before making
a typed `action_sequence`. The existing protocol driver opens the live launch
menu and landing conversation. It checks ownership, pilot, the authored station
hangar and group membership with fresh identities. The run preview lists the
pilot reward and proximity preparation used by the fixture and the possible
cleanup of its own two-character group. During launch setup, an actor without a
ship receives the original starter ship. The land setup puts the ship within
normal comm range. The replay report separates setup from measured actions.

Use explicit timeline clips to separate independent actions and omit setup
transitions. A clip containing unsupported activity remains unapproved. The
coverage inventory in the server repository tracks other player travel,
gameplay and client-side entry points.

The live Ord recording and replay gate passed for one dedicated pilot. Group
recording and replay have component coverage. Live group acceptance requires a
second available dedicated actor.

## Check system message routing

Use this optional check with a **trusted local client-tools checkout** and
a C++ compiler. The command builds and runs native code from that checkout
with your privileges. Review the source and toolchain before running it.
Set `CXX` to a single executable if needed. For MSVC use a Developer Command
Prompt.

```text
python -m swg_test_studio.client_routing --client-checkout /path/to/client-tools
```

The check uses the checkout's receiver and message header with a small UI
test double. It verifies the chat channel, number of writes and formatted
text for leaderboard notices, quest messages and ordinary messages. Run it
against each revision to compare results. Exit codes are 0 for a pass, 1 for
a routing mismatch and 2 for setup or compilation errors. The regular unit
suite uses synthetic fixtures and does not compile the checkout.

Verify live delivery separately with a sender, a recipient and an unrelated
observer. Record the build and the chat tabs that actually received the notice.

## Check waypoint capacity

Use a trusted client-tools checkout and a C++11 compiler. The command compiles
and runs local source code with your privileges. Review the checkout and
toolchain first. Set `CXX` to one executable or use a Visual Studio Developer
Command Prompt for MSVC.

```text
python -m swg_test_studio.waypoint_capacity --client-checkout /path/to/client-tools
```

Add `--sanitize` with Clang or GCC to enable AddressSanitizer and
UndefinedBehaviorSanitizer. The check compiles the checkout's configuration
unit and current player count and Datapad methods. Test doubles supply
configuration values, waypoint entries and the two meters. The 24 cases
include the 250 default, explicit overrides, zero capacities, text rounding,
bar widths and repeated updates on the same widgets. Exit codes are 0 for a
pass, 1 for a display or configuration mismatch and 2 for setup or tool errors.

The over-limit case injects 251 entries to check the requested text and
width before clipping. Verify on-screen rendering, creation at 250, rejection
of 251, deletion, replacement and persistence in a matching client and server.

On checkouts with the Guild and City waypoint controls, add `--first-open`
to run 12 more layout cases. This second check also needs the checkout's
Win32 UI library sources. It compiles the registry sizing block, Datapad
meter method and the client's page and widget packing code with a small
horizontal layout fixture. It compares both meters on first display,
reopening, resizing and a Data volume change.

With one waypoint and a limit of 250, the label rounds down to 0%. The
expanded track has 353 usable units, so both opens should request one unit
of fill. A zero-width fill is expected in the narrow control with 241 usable
units. These measurements are logical widths before rendering.

## Check server waypoint commands

Use a trusted dsrc checkout and a JDK with `javac` and `java` on the path.
Review the checkout and toolchain first. This command compiles and runs
selected source from the checkout with your privileges.

```text
python -m swg_test_studio.waypoint_commands --dsrc-checkout /path/to/dsrc
```

The check follows both Guild and City commands from their source table
through the player hooks and registry handlers. It checks the rejection
messages for players outside those groups. The default checks use test
doubles for delivery and storage. Use `--table` with a candidate source
table to compare registrations.

For live testing, verify the effective mounted command table before logging
in. A newer source table can be shadowed by an older asset. Try each route
on a separate eligible character and compare the visible response with the
one received by an unrelated observer.

## Verify and coverage limits

```text
python -m unittest discover -s tests -v
python tests/gui_smoke.py
```

The hidden-window smoke checks Studio's own widgets; it is not game rendering
acceptance. Protocol/server, unit/component and Windows visual outcomes remain
separate. The accepted live gate used one dedicated actor in the retained isolated
SWG fixture, a matched ELF64 server/driver and actual native recording events.
All three selected cases replayed with fresh offered dialogs, settled arrivals,
full unload and saved-position checks. The complete raw capture is retained;
login/setup transitions outside the explicit clips remain unsupported as whole-
timeline replay. Other bundled server recipes have schema/adapter coverage and
their own server acceptance history; they were not all rerun for this milestone.
Human recording, general movement, other terminal compilers and larger
recording rosters remain open. Stage 8 acceptance remains owned by the SWG server project
and is not changed by this application.

### Configure an existing registered tester character

Use `swg_test_studio.shared_character` from the protected operator host with
`loginRegistered` in `disposable/fresh_create.mjs`. This path requires an existing
ordinary character. It never creates, substitutes or logs in a replacement.
The separate isolated fixture tooling keeps its own restrictions.

* Use the authenticated roster and the connected World's first scene, level and
  roadmap to construct `Registered`. Keep that original object through verification.
  Resolve `Settings` against the matching server source root with `resolve`.
  Omitted level preserves the original level. An explicit level can move up or
  down within the selected table. A primary profession switch selects the exact
  roadmap, including each Trader branch. Switching or lowering resets expertise
  allocations and rebuilds primary skills, XP, working skill and level stats.
  Authorize these effects explicitly. The helper skips bonus roadmap rewards,
  leaves unrelated skill trees alone and refuses an in-progress NPC or token respec.
  Use `skill_tree` alongside a primary profession, or specify a supplemental
  profession alone to keep the existing primary. This grants through the named
  skill or the entire selected tree. Supply an explicit faction for GCW rank.
  Existing opposing allegiance is rejected. Inventory templates are minimum
  direct object counts, including repeated entries. No extra objects are removed.
* Render `studio_shared_character.java` with `render` using RSA public SPKI DER
  (2048–4096 bits), an immutable installation digest and a private persistent
  directory shared by all authorities. Compile with Java 11 against the matching
  server classes. The sole output is `script/test/studio_shared_character.class`.
  The operator needs the stock ServerConsole executable and the same private
  directory (0700, files 0600, no links). Keep the signing key and issuance
  decisions outside the game. Never place private inputs in a release.
* Use separate baseline, apply and verify permits. For each, resolve a fresh
  `Scope` with a random 256-bit use ID and current server worker. The assignment
  digest must commit to the authenticated operator, tester, role, slot, profile,
  grant, attempt, instance, current generation, exact settings and allowed changes.
  The session commitment binds the actual connected lifetime. Independently
  check ownership, eligibility, conflicts, holds, settings and expiry at both
  issuer and operator. Keep the protected reservation through confirmation.
* Call `envelope`, then `challenge(console, payload, current)`. Have the external
  operator call `sign` with the same typed inputs, prior Observation or None,
  challenged bytes, atomic off-game `authorize_once` and a SHA256withRSA signer.
  Call `execute(directory, console, challenged, signature, current)` in the
  protected local peer. The current callback checks the exact authorized bytes
  including the challenge when present. Only the opaque use ID reaches the
  console. Require trusted console transport and trusted game processes.
  Restrictive modes cannot isolate privileged processes sharing a UID.
* Skip apply when baseline is satisfied. Otherwise use the original baseline
  Observation for apply on the same connection. After ordinary logout and
  confirmed exit, independently authorize a second login using the saved level
  and original roadmap. Pass the satisfied Observation to verify on the new
  session. Require both World and helper readback. A digest covers actual
  skill membership and inventory counts. It is not an item list.
* Cancellation must use `withdraw` with the same worker, scope and original
  challenged bytes. Require the matching nonce commitment. Invalidate
  pending requests before releasing authority. A spent record alone cannot
  confirm effects. On any ambiguous outcome retain the reservation for
  reconciliation. Do not retry, resume or delete spent records. Game mutations
  can partially succeed. Removing the helper cannot reverse them.

#### Separate operator and game hosts

Use one `OperatorPeer(create, read, console)` in the protected Python operator
process. No Python runtime is needed on the game host. Supply authenticated
callbacks bound to the approved directory, executable and worker lifetime.

* `create(use, kind, data)` exclusively creates the one file named by the
  lowercase hex ID and suffix `permit` or `spent`. Verify the private parent,
  no links, ownership, permissions and file identity, force the file and
  directory, then return the exact bytes independently read from that file.
  Raise FileExistsError on collision. Never replace a record.
* `read(use, kind)` verifies that same file and returns the actual bytes.
* `console(worker, method, use)` returns the stock console response bytes
  for the fixed class and challenge, runPermit or withdraw only. Keep the
  transport private. No caller-supplied commands or paths are accepted.

Call `peer.challenge(payload, current)`, externally authorize and sign, then
`peer.execute(challenged, signature, current)`. To cancel before submission
use `peer.withdraw(scope)`. The peer retains the original challenged bytes.
An exception leaves the reservation unresolved. The external authority
owns durable issuance, live authorization and reconciliation across restarts.


#### Observe one connected registered character

Use the matching Java 11 helper and the protected operator peer above.
Observation requires a separate one-use read authorization. It grants no
character changes. The operator supplies the registered identity privately
and the expected scene from the current authenticated World session.

```python
from swg_test_studio.connected_character import Subject, ReadGrant, observe_connected

subject = Subject(character_id, username, full_name, station_id, scene_id)
grant = ReadGrant(deployment, assignment, session, issued, expires, use)
sample = observe_connected(peer, subject, grant, workers=enumerate_workers,
                           current=current, authorize_once=authorize_once, signer=signer)
```

* Bind the current generation to the protected assignment and session. Use
  the existing digest format and Unix seconds. Before and throughout the
  read, `current(subject, grant)` must independently confirm live authority,
  registered ownership, authenticated session continuity and no known
  transfer or conflict. It needs no earlier observation or worker ID.
* Supply only the complete authenticated bytes of Central's fixed
  `game enumerate` response through `workers()`. Preserve line endings.
  The exact scene must resolve uniquely before and after the read. The
  selected logical ID, process ID and address digest must stay unchanged.
* `authorize_once(subject, grant, route, challenged)` must validate the
  exact observation payload, consume the grant durably off-game and return
  true before signing. Keep the signing key external. The helper checks
  the attached client, local authority, logical ID, JVM PID and start,
  identity, ordinary privileges and scene on both sides of the claim.
  Any uncertain outcome requires operator reconciliation.
* `Connected` includes the actual body template, primary roadmap, level,
  stored last-login value and worker lifetime. Compare against a previous
  trusted lifetime when continuity matters. During handoff the destination
  can change before the old worker clears its attached client and cached
  authority. Even two matching reads cannot exclude that interval or
  establish prior transfer history. Reject any known transfer or conflict.
  The sample alone cannot certify that a migration is absent.
* Exterior samples include XYZ and yaw in radians. Speed is unknown when
  native zero could also mean a missing controller. Contained subjects
  return no ground pose. Use `movement_pose(sample, actor, scene, sequence,
  confirmed=confirmed)` only when the caller independently ties that
  subject and observation to the exact move. A pose has no command receipt.

#### Existing character body changes

Keep the original authenticated `Registered` throughout. For a change, the
operator must authenticate the original and target body, sex, profession,
roadmap and level. Sign both ends of the transition. The console envelope keeps
its field count. Body and roadmap fields encode `old>new` when changed.

Species changes require a separate disconnected operation **before** setup.
The game derives its species from the persisted creature template. A costume
cannot satisfy this check. Keep sex unchanged. Use `character_body.convert`
only with a deployment-approved, exclusive serializable `offline_transaction`
exposing the matching game and login tables through the same DB-API cursor.
No connection or permission is supplied by Studio. Both writes must commit
atomically. An exception must abort both. Never emulate this with two commits.

* The host resolves `BodyChange` from registered ownership, server template
  mappings, cluster, account features and the authorized settings. `current`
  must verify those facts, the assignment, absence of active sessions and
  exclusion from cached loads and saves until a fresh reload.
* `retain` consumes the authorization once and durably saves complete original
  images for recovery. `prepare` must validate or normalize the target's
  customization, scale, hair and equipped objects in the same transaction.
  Refuse incompatible or unknown state. Callbacks must return literal true.
* Studio checks both original bindings and writes just their template IDs
  under the same character ID. It checks both results before commit. Require
  independent postcommit readback and verified cache invalidation before login.
  Keep the operation held on any uncertainty. No create or restore fallback.
* Pass the independently authorized `transition={before,after}` to
  `loginRegistered`. Each side has body, species, sex, profession, roadmap and
  level. Both rosters must show the target body. The first World must show
  original profession and level. The helper checks native species, reconciles
  the old and new species skill via the game's innate grants, and checks actual
  primary skill membership. Require the second World to confirm the requested
  roadmap and level and the independent helper read to confirm saved state.

### Ordinary Mac client actions

Use `disposable/ordinary_actions.mjs` in the authorized tester process.
`worldActions` attaches to one existing stock World through its Peer constructor.
If the host already wraps the peer, use `ordinaryActions({...options,peer})`
instead and forward every raw owner packet before normal handling. Call
`close(error)` on loss. Keep both the connection and its sequence allocator
exclusive to the authenticated session.

```js
const client = await load(library) // disposable/fresh_create.mjs
const {Peer, actions} = worldActions({
  client, actor, nextCommand, current, authorize, signal,
  catalog, itemInfo, ground, readPose, renderer
})
world.start(target, Peer)
```

The host provides a live AbortSignal, an increasing sequence allocator and
synchronous permission checks. `current()` returns actor, scene (terrain path),
connected, ordinary, current, inventory, level, roadmap and faction. For movement
also supply exterior, parent, posture, mounted and walkSpeed. `authorize(request)`
must check the exact action, current session, game eligibility and exclusive
input. Only one action can be pending. A missing server response stays unconfirmed
until a matching event, rejection, explicit cancellation or session loss.

* `readItem(id)` returns observed parent, arrangement, resolved slots and the
  replicated count as quantity, with null for missing data. `equip(id, arrangement)`
  and `transfer(id, destination)` move whole owned objects, including into a
  worn volume container or back to inventory. Require successful command removal
  and an observed containment change. Supply `itemInfo(id, template)` from
  matching item data with tangible, transferable, container, category and
  arrangements (arrays of simultaneous slot names). The stock ItemTemplates
  reader resolves arrangements and volume limits. Check capacity, slot conflicts
  and restrictions in authorize. No stack splitting or automatic replacement.
* Supply the output of Python `swg_test_studio.expertise_catalog.expertise_catalog(root)`
  from the matching game source. `expertise()` reads skills, learned rank IDs,
  remaining points and the actual owner modifier map (base and bonus). Modifiers
  are null before their baseline and may update after skills. `purchase(rankIds)`
  accepts exact skill names including each selected predecessor, in prerequisite
  order within each tier. It sends a single ordinary request without a reset and
  waits for observed learned ranks. No implicit prerequisite purchases.
* `walk([x,y,z], speed)` sends one paced exterior step. The owner supplies
  `ground(from,to)` to validate distance, pace and walkability including height.
  `face(yaw)` and `stop()` send stationary movement. Angles are radians from
  positive Z. `position()` returns the last received pose and its source.
  Stock motion updates are quantized. A matching self update is not guaranteed.
  For precise feedback supply `readPose({actor,scene,sequence,signal})` backed
  by an independent authoritative observation of the same move. Return those
  identifiers, authoritative=true, parent, position, yaw and speed. Always use
  the returned pose, which can differ from the requested point.
* `view()` returns null without a compatible renderer. An optional trusted
  `renderer(pose,signal)` must return a real rendered frame with rendered=true,
  actor, scene, position, yaw and image for the same observed pose. The current
  stock indoor viewport supplies no synchronized outdoor capture.

### Reversible outdoor positioning

The optional `swg_test_studio.exterior` module operates on one already
assigned, connected ordinary character. It leaves registration, creation
and the existing observation helper unchanged. An operator must separately
render `studio_exterior.java` with `exterior.render(public_der, deployment,
directory)` and compile for Java 11 against the compatible server classes.
The output is `script/test/studio_exterior.class`. Use the existing protected
one-use storage and signer rules, a separate fixed class binding and unique
uses across purposes. Grant no general console access. No new listener,
account, character, destination list or inter-galaxy operation is provided.

Construct `Exterior(subject, galaxy, deployment=..., assignment=..., ...)`
on the protected operator host. Use a registered `connected_character.Subject`,
the SHA-256 hex digest of the exact UTF-8 cluster name, and the existing
deployment and assignment commitments. Bind these named arguments.

* `create`, `read`, `console` and `workers` follow the operator peer and
  Central contracts above. Restrict console to the exterior class.
  `observe(subject)` uses a separate fresh `observe_connected` read on
  the existing character class. Retain one authenticated session and
  assignment across scene changes. Only the expected scene changes.
* `grant(subject, purpose, point, origin)` returns a fresh `ExteriorGrant`.
  `current(subject, grant, purpose, point, origin)` rechecks exclusive
  authority over this actor, deployment, session, same galaxy, permitted
  outdoor bounds, scene availability and absence of conflicting activity.
  Allow only the exact authorized handoff. Hold custody of both workers
  through completion. Cross-scene observation cannot lock a remote scene.
* `safe(sample, field, purpose)` must positively validate safe standing
  ground, height, allowed travel, clearance radius and character state.
  Require independent evidence for missing facts or possible self-collision
  at the origin. Never treat a missing measurement as clearance.
* `authorize_once(subject, grant, worker, challenged, origin, survey)`
  validates the full challenged bytes, approved point, fresh measurements
  and protected original return record, then consumes authorization
  durably off-game. The existing external `signer(challenged)` signs only
  approved bytes. Allow separate purposes survey, outbound, return and
  heading. A read or creation approval cannot authorize positioning.
* The signed SC1 identity fields use the connected observation encoding.
  Fields 14 and 15 bind the addressed PID and address digest. Fields 16–24
  hold the cluster digest, source XYZ and yaw in degrees, destination scene,
  destination XYZ and radius, login, source JVM start milliseconds, survey
  receipt, target start or restoration yaw, and origin digest. Unused fields
  are dashes. Field 25 is the addressed logical worker, 26 is the SHA-256 of
  `studio_exterior/` followed by the purpose and 27 is the challenge.
* `arrived(request)` must confirm a genuine matching World arrival or
  heading update from the authorized client. The operator must retain the
  original protected measurements and request across the handoff. Never
  trust values resubmitted by a tester as the original measurement.

Call `capture(radius)` and retain its returned origin before moving. Pass
`move(origin, Point(scene, x, y, z, radius))` the approved destination.
After the World event call `confirm(request)` for a separate current read.
Use `restore(origin, current_scene)` to survey and request the measured
origin again. If the return event shows a changed heading, use
`restore_heading(return_request)` after arrival. Confirm the final request
independently. Confirmation requires the original identity, session, login,
body, roadmap and level, position within 1 cm and, for restoration, yaw
within 0.001 radians. A request receipt alone proves no movement. Stop on
uncertainty and preserve custody for reconciliation. No automatic retry,
timer, rollback or claim of uninterrupted authority is implied.

`measure(current_scene, point)` returns the actual terrain height when
available, object collision in the requested sphere, water in the enclosing
horizontal rectangle, region names and same-scene server line of sight
from the player. Native zero height is ambiguous. A null region result
cannot distinguish an empty result from a failed conversion. Both remain
unknown, as does sight across scenes. Sphere collision can include the
actor and cannot establish path clearance. The stock constant-return
location validity check is unused. A new destination survey precedes each
warp and detected collision or water blocks it.

#### Expected outdoor scene changes on the ordinary Node World

After checking the supported client module hashes, apply
`installSceneTravel(source)` from `swg_test_studio/scene_travel.mjs` after
the normal sync handling and before loading World. Bind once before start.

```js
const travel = world.bindSceneTravel({
  session, galaxy, initial, signal, current, authorize, verified
})
// Arm before submitting the approved leg through the operator.
const after = travel.expect({from, to, purpose, use})
// Supply the separately verified request receipt once.
const event = await after(receipt)
```

Use the exact terrain paths, authenticated session, galaxy and unique
one-use commitment. The synchronous protected host checks
`current(world,peer,actor,session,galaxy,leg)`, `authorize(leg)` and
`verified(leg,receipt)` must return true only for the original connection
and exact approved identity and request. The initial scene has no leg.
Outbound leaves the initial scene. Return targets that same initial scene.
The original receiver handles CmdStartScene, actor baselines, server ready
and client ready. Early arrival is retained until receipt verification.
The event position and yaw are the scene start values. Require a fresh
independent connected observation to verify actual arrival and restoration.

Wire existing scene observers to the same authorized leg. A stale observer
that rejects all second scenes will still stop the client. Keep the host
in exclusive control because the wire carries no grant ID. Abort the
signal or call `travel.stop()` on loss of authority, interrupted submission
or closure. No second receiver or elapsed scene-loading cutoff is used.
Same-scene transforms and heading changes need their own event evidence.

#### Destination-local clearance measurements

Pair the F2 exterior helper with the matching Python adapter. The original
registered character helper and its observation contract stay unchanged.
Earlier six-field survey responses have no verified clearance or sight
and cannot authorize movement with this adapter.

`measure(scene, point).clearance` reports these facts on the addressed
scene worker. For the source, measure at the occupied position before
departure. For the destination, repeat after arrival with the local actor.

* `heights` contains the center and eight evenly spaced perimeter samples
  starting along positive X toward positive Z. Each known value requires
  a nonzero finite height and an exact same-scene, world-cell hit with
  matching XYZ from the terrain and clear-sphere query. Equal search and
  object radii prevent lateral relocation. Missing or shifted hits stay
  unknown. `max_radial_grade` is the largest absolute center-to-edge rise
  divided by requested radius, available only for nine resolved points.
  Water includes the enclosing rectangle and resolved ground samples.
* `static_hits` contains the original center sphere and four enclosing
  spheres covering a cylinder of radius r and height 4r above the requested
  point. The bound is conservative. Require the operator to establish
  that the requested dimensions cover the actual upright actor.
* `nearby_overlaps` counts locally observed object and creature candidates
  within 6r whose position and collision radius intersect that cylinder.
  The exact attached actor at the sampled point is excluded. Other objects
  remain included. `unresolved` counts uncertain candidates and unavailable
  range queries. These aggregates cannot classify every object's mobility,
  prove dynamic clearance or exclude traffic beyond the local sample.
* `actor_radius`, `posture` and positive `moving_speed` describe the local
  attached actor only. Zero velocity also occurs without a controller, so
  `stopped` is false for measured movement and otherwise unknown. Full body
  extents, controller presence and complete buildout residency
  (`loaded_coverage`) require independent evidence. Height queries may
  load chunks. They cannot establish prior coverage.
* Local sight requires an attached authorized source, matching scene,
  exterior endpoints and resolved ground at both horizontal locations.
  It reports the stock ray to the requested XYZ. Null regions and missing
  sight stay unknown. No clearance field alone grants permission to move.

### One ordinary learned ability

Use `abilityCatalog` and `ordinaryAbility` from
`disposable/ordinary_ability.mjs` inside the authenticated registered World.
Construct one observer before the scene and owner baselines. Forward
`ability.raw(packet, event)` once per packet from the existing receiver,
including controller packets that return no decoded World event.

```js
const catalog = abilityCatalog(orderedCommandRows, verifiedRanks)
const ability = ordinaryAbility({
  client, peer, current, authorize, catalog, signal, onObservation
})
// After the owner is ready, for one caller-selected authorized action
const grant = ability.learned(commandName)
const removal = await ability.activate(commandName, target)
const observations = ability.read()
```

* Supply trusted matching command rows in native load order with effective
  column names, including server-only, visibility, disabled and privilege
  flags. Later overrides supersede earlier grants. `verifiedRanks` is an
  optional Map keyed by exact command name from independently verified game
  data. Missing rank stays null. The live command map's grant count is a
  reference count. The adapter requires a positive exact characterAbility
  grant and rejects privileged or hidden commands.
* Use the matching client Reader, opcode, readPool and mergePool. The peer
  provides actor, nextCommand() and the existing synchronous send(packet).
  Synchronous current() must return actor, scene, session, connected,
  ordinary and current. The host must verify the original ready actor
  and lifetime, serialize commands and authorize the exact request via
  authorize(request). Stop on disconnect, abort, actor loss or scene change.
* Choose `self`, `none` or an authorized target object ID. Untargeted
  commands send a zero target even for self-directed use. Required and
  all-target commands require an explicit subject. Location payloads,
  free-form command arguments and server-only actions are unsupported.
  The registered Node client has no bound toolbar UI. This is a protocol
  enqueue only. The row's toolbarOnly flag is retained for host policy.
  Require a real client binding when toolbar interaction is required.
* The promise resolves on the matching queue removal, including rejection.
  Inspect the raw sequence, wait, result and detail. Timers require both
  sequence and command CRC. Primary and secondary cooldowns report group
  CRC and current and maximum seconds. A name appears only on CRC match.
  Failure and retry flags never trigger another send.
* Read observations until the caller's genuine completion event, then
  call `ability.close()`. The optional synchronous onObservation receives
  ordered copies. Health and Action changes, maxima, learned skills,
  modifier base and bonus values, flytext references and combat proc flags
  are owner-stream observations. They can precede or follow removal.
  No sequence links those changes to the command. Regeneration modifiers
  are reported when replicated. Actual regeneration amounts, proc causes
  and unseen notifications cannot be inferred from pool changes or silence.

### Retain an expired, never-entered offer

`swg_test_studio.retained.Manager(ctx, queue, verify_issue, verify_absence)`
runs only in the authenticated manager host. Use the original board
context and the matching fresh queue implementation. The method
`archive_unentered(case, expected_version, attempt, expected_commitment,
evidence_ref)` requires the complete assigned-row fingerprint and a pinned
file under `evidence/` or `results/`. It handles only a separated offer with its original adjacent
assignment and predecessor audit entries. It never dispatches or sweeps.
The frozen result contains before, after and reservation fingerprints.

The host supplies two trusted checks under the same immediate transaction.
Both receive the original root, a state copy, the offer copy and the
evidence reference. Neither may open another transaction or issue work.

* `verify_issue` authenticates independent original evidence including the
  signed predecessor, exact request, full approvals, roster, issuance time,
  deployment, generation and code at issuance. Return the independently
  authenticated original offer and predecessor as a pair. A hash alone
  cannot authenticate these records.
* `verify_absence` must return literal true only after confirming the
  protected denial, pending request, absence of entry, claim, consumption,
  actors, receipts, competing writers or conflicts across all host ledgers.
  Keep exclusive custody through commit. Reject missing evidence.

The terminal row retains its original allocation and history. Use the
updated board connection factory for every writer. Older connections
without the reservation validator cannot commit updates on a protected
board. Existing conflict triggers remain installed. The manager must
confirm compatible imports before archival. Use `pull.active` for resource locks and `pull.client_demand(state,row)`
for board client charges. A verified terminal unentered offer keeps every
lock and consumes zero clients. Detached clients remain charged unless the
original exit attestation and manager review agree and no peer is uncertain.
Under the shared driver gate the host must still include every live or
uncertain continuation in `ordinary_profiles.charged(state,live)`. Omit a
detached driver mirror only after independently confirming its exact client
ended and no continuation is outstanding. No lease or identity is released.
`pull.occupied` excludes the unentered human. Use `maintenance_sessions`
only for the maintenance drain. Existing holds remain independent.

### Stable Mac operator signing

In the trusted operator process, call
`swg_test_studio.installation_signer.create(deployment)` explicitly once
for the immutable SC1 deployment ID. Pin the returned `.pin` (SHA-256
of the public SPKI DER) independently in protected installation settings.
Use `.public_der` with `shared_character.render`. Switching from another
key requires one coordinated helper update. Subsequent operator processes
under the same local account call `open_existing(deployment, expected_pin)`
and pass `signer.sign` as the final callback to `shared_character.sign`.
Keep authorization, current assignment, challenge and one-use checks in
that flow. Never expose the signing callback to testers.

The Mac system OpenSSL provider uses a private RSA-3072 file in
`~/.studio-sc1` (0700 directory, 0600 key). Creation excludes the directory
from Time Machine before writing. Use a dedicated trusted local account
outside sync and other backup tools, which Studio cannot control. Processes
running as the same OS user can read the key. Never copy it to a game,
board, log or repository. Missing, unsafe or mismatched keys stop the
operation. Never fall back to creation on an open error.

### Choose creation or modification explicitly

Import `beginCharacter` from `disposable/character_entry.mjs`. Call
`await beginCharacter(mode, request, client, authorization)` for each role.
The tester selects the mode. The trusted host supplies an independent
matching `authorization.mode`, catalog, current callback and optional signal.
Check exclusive account or character reservation, role, expiry and the
exact operation in that callback. Never derive authorization from the draft.

* `create` accepts username, name, role, expires and settings for
  `createOrdinary`. It defaults to a reserved empty ordinary account.
  On confirmed creation use `takeEnrollment(receipt, authorization.current)`
  once and `bindWorld` with a fresh approved login snapshot.
* `modify` accepts profile, role, expires and optional previous and transition
  for `loginRegistered`. It returns the exact registered session and observer.
  A missing or mismatched character stops the operation.

Neither path changes modes on refusal. Login or creation alone does not
apply scenario settings. Use the existing authorized shared character
baseline, apply and reconnect verification for the bound actor. A requested
level requires that helper. Species conversion on an existing identity
requires the separate atomic game and login persistence provider.

### Current ordinary World readback

Feed each original World packet from scene start to the session's
`observation.raw(packet)` and `actions.raw(packet)` on the same receiver.
Keep feeding after login verification. `observation.read()` preserves the
login result. `observation.current()` follows level and primary roadmap.
Close both readers on disconnect or scene change.

Use `actions.readCharacter(observation, characterCatalog, previous)`
with the creation catalog and the matching expertise catalog supplied to
`ordinaryActions`. Omit previous initially. Pass back a sample from this
session to compare modifiers. The result lists sources and missing fields.
Rank names are observed learned skills. Available points are calculated
from the matching level table and learned ranks, never an independent
server counter. A missing modifier has no numeric delta. Changes alone
cannot establish their cause. Reading sends no commands.


### Add to an assigned ordinary account

For a populated account, set `roster: 'append'` on both the create
request and the matching local host selection in `beginCharacter`.
Keep the existing exclusive account reservation through confirmation.
The local `current` callback receives the selected username, then the
station, galaxy and frozen `existing` ID list before creation. This is a
local ownership and concurrency check. No Studio login, signer or prompt
is involved. Ordinary game login and creation permissions still apply.

Creation checks advertised roster capacity and requires a new ID from
the server. The original roster must match by ID, name, template, galaxy
and type on confirmation and again at World handoff. Use the exact
in-process binding from `takeEnrollment`. A changed roster after submission
is uncertain. Do not repeat or switch accounts. The ordinary route keeps
the existing ten-letter character name format and 15-byte account limit.

### Direct progression in a QA game build

**Integration status** — The ordinary client does not have a level setter.
The internal Java 11 component in
`devtools/server_qa/progression/StudioProgression.java` requires an authorized
game build with a trusted same-login caller and result delivery. This
repository does not install either. Keep setup unavailable until both are
bound and verified. Do not launch a character expecting the client to
supply missing settings. Terminal setup is withdrawn.

The local tester host owns the current exclusive selection. Use
`beginCharacter` only for the selected mode. For create, confirm the
new roster ID and pass it as createdId. For modify, bind the exact original
profile and use zero for createdId. Resolve `target(settings,binding,catalog)`
from `disposable/progression.mjs` with the matching character catalog,
primary profession key (including Trader specialty), integer level and
optional species, sex and expertise policy. The body must already match.
Choose body at creation. No species conversion on an existing actor.

Only the trusted QA game caller in package `script.test` may invoke
`StudioProgression.apply(self, selection, target, current)` once on the
authoritative game thread. Bind the exact current session, initial level,
roadmap, body, scene, login, account, name and station independently.
The final argument checks local game-side validity of that same operation.
Keep selection checks on the tester host through completion. Never take
authority from client packets, a timestamp, a shared writable file or a
constant true callback. No script command or listener is provided.

The component applies the game table's skill prefix, working skill,
progression XP and level. The default `preserve` keeps earned ranks and
rejects incompatible trees or insufficient points. Explicit `root-only`
clears trained ranks if present and requires the root. Neither buys ranks.
A game API error can follow partial effects. Withhold handoff and never
automatically replay. No database transaction or persistence guarantee
is implied.

Deliver the measured Result only to the same operation. Serialize character
IDs as decimal strings. Call `readPrepared({mode,binding,createdId,login,
target,result,observation,actions,catalog,current})` on the same World.
Use the actual numeric server login and synchronous local ownership check
`current(binding)`. A mismatched selection or result throws. A null sample
requires further owner updates. Only the returned matching sample is ready.
Points are derived from level data and actual ranks on both sides.

### Event-driven ordinary Studio World

Use `const client = await load(library, {ordinaryWorld: true})` from
`disposable/fresh_create.mjs` for the entire session, including login.
Construct `new client.World(handoff, emit, end, assets)` and use the same
`start(target, Peer)`, `action({kind:'leave'})` and explicit `close()`.
The optional World removes the startup and leaving deadlines only. Scene
baselines, server readiness, transport behavior, game permissions and
ordinary cancellation still apply. Existing source loaders can instead call
`ordinaryWorldSource(source)` from `swg_test_studio/ordinary_world.mjs`
on the pinned original World before applying `install1596` and their hooks.
Use one integration path. Neither modifies the installed web client.

`world.lifecycle()` returns a frozen snapshot. `end(reason, snapshot)`
preserves the original close code and final phase. Logout starts as
`notRequested`. A submitted request stays `pending` even after a zero
command result or loss of transport. A correlated nonzero logout result
reports `refused`. A personal stock `@logout:aborted` also reports `refused`,
even after queue success. Only a server LogoutMessage after the request yields
`confirmed`. An unrelated LogoutMessage is `unsolicited`. The optional
`sitResult` and `logoutResult` carry sequence, numerical result and available
detail. Refusal does not force a disconnect or a retry. If the game stays
silent, the host can explicitly cancel and retain the pending state.

The ordinary World emits `{type:'lifecycle',snapshot}` on owner posture,
leave command replies and recognized personal logout notices. The last
observed `posture` is null until measured in this scene, then `{code,name}`
(including `incapacitated` and `dead`). A separate `sitRefusal` records
`{result,detail,locomotion}` on rejection. Missing or unknown labels stay
null. `mustBeSitting` and `logoutAborted` record independent system notices
during leave. Neither posture nor a refusal establishes a cause of death,
save or disconnect. For a stock `closed` error, `transportReason` distinguishes
`terminate` and `unreachable` when observed, otherwise null. Custom loaders
must apply `ordinaryTransportSource(path,source)` to manifest-checked
`lib/udp.js` and `lib/game-peer.js` for that distinction.

For a game-offered clone list while ready, use the existing World with
matching assets. Inspect the current `window` event and its enabled list.
Send `world.action({kind:'pageEvent',token,event:change,row})` for the
chosen offered row when subscribed. After the prompt update use the
latest token and enabled OK button's event for that row. No choice is
automatic. A page response alone cannot establish revival.

### Owner-only progression notifications for QA builds

Compile both Java files in `devtools/server_qa/progression` with the
matching game classes. The trusted game-thread caller keeps one
`ProgressionOwner.pending(self, selection, sameLogin)` instance per
selected login. The supplier must check the actual login lifetime and
controlled self, including replacement or transfer. A login timestamp alone
is insufficient. Call `complete(result)` once after successful application
or `failed()` on application failure. Invalidate the instance on logout,
replacement or unload. Never retry an uncertain send.

The stock Java `sendConsoleMessage(self, text)` resolves only that object's
attached client and sends a reliable ConGenericMessage with message ID zero.
The reserved STUDIO1 payload carries a fresh per-login correlation, character
ID and login time, followed on success by the measured Result. It carries
no account credentials or commands. The stock call returns no delivery
receipt. Other console output can share this transport. Neither the payload
nor its correlation proves authorization or independently authenticates
the producing script.

In `disposable/progression_owner.mjs`, construct
`progressionOwner({client,binding,current,claim})` once before the first
World packet. On the existing peer, return early only if
`owner.raw(packet)` returns true. Pass other packets through unchanged.
Stop on any decoder error and call `owner.close()` on session loss.
Both callbacks are synchronous. `current(binding)` must check the original
session and selection. `claim({characterId,login,correlation})` must reject
a correlation already used across sessions and associate a fresh one
exclusively with this receiver. Both must return literal true.

`owner.pending` resolves to the observed tuple. `owner.prepared` resolves
to that tuple plus `result`, or rejects on failure or premature close.
Keep this data private. Check the independent current assignment and
same-login association, then compare actual game state with
`readPrepared` before handoff. This outbound component provides no
inbound settings path, enrollment rights, login hook or deployment.

### Ordinary personal waypoints

Use the existing `worldActions` or `ordinaryActions` connection above.
Feed it from before the first scene and owner baselines. Keep the current
character's input exclusive while a request is pending.

- `actions.readWaypoints()` returns null until the actor and its contained
  player object have completed baselines and PLAY view 8 has supplied the
  full map. The detached snapshot has `actor`, `player`, `revision` and
  `rows`. Each row has decimal string `id`, `name`, XYZ `position`, `cell`,
  `sceneCrc`, `appearance` CRC, `color` and `active`. An empty array is a
  measured empty list. Lost continuity or ownership invalidates the list.
- `await actions.createWaypoint({position:[x,y,z],name})` requests one
  normal waypoint on the current scene. Supply coordinates and a nonempty
  name of at most 250 UTF-16 units. Longer names would be truncated by
  the server and are rejected before submission. The ordinary game enforces capacity.
- `await actions.deleteWaypoint(id)` accepts one exact ID from that map.
  It rejects scene objects, unknown IDs and missing or stale lists.
- The existing synchronous `authorize` receives kind `createWaypoint` or
  `deleteWaypoint`, actor, player, revision, scene, sequence and the chosen
  name and coordinates or ID. Optional `onWaypoint({actor,changes,notice})`
  reports add, set and erase rows in wire order and the personal capacity
  notice independently. An erase carries the removed row.

While awaiting a waypoint action, `actions.readWaypointProgress()` gives
a detached snapshot of kind, sequence, map revision and correlated queue
reply (null until observed). For creation, `added` lists surviving new IDs
with independent `nameMatches`, `sceneMatches` and `positionMatches` flags.
For deletion, `present` reports whether the selected ID remains. Without a
pending waypoint action it returns null on the active session. This local
read sends nothing and cannot establish packet delivery.

Results include `status`, `sequence`, `reply` when available and an `after`
snapshot. An observed change requires both a zero queue result and a new
matching ID or removal of the selected ID. Multiple new matches give
`ambiguous` with no selected ID. A nonzero queue reply or an observed
capacity refusal during creation gives `refused`. The capacity notice and
map updates carry no command sequence. They cannot establish causation.
Silence leaves the request pending until evidence, explicit cancellation
or disconnect. No automatic retries, bulk changes or UI assertions.

### Drag within a dedicated Mac game window

Compile `swg_test_studio/game_drag.swift` into the already authorized
tester host. On its main actor use
`GameDrag.post(window, path: points, ownsForegroundInput: check)`.
This library has no launcher or enrollment. The separate Mac capture
workflow remains read-only.

The host must already have an idle, dedicated, unreserved Wine game
window and exclusive foreground input throughout posting and delivery.
Use only its independently verified PID, window number, launch time in
Unix milliseconds, exact executable, Quartz frame and game content rect.
The frame uses global top-left Quartz points. Content and path use
window-local top-left points. The approved helper's outer dimensions
(1024 × 800 within 2 × 3 points), edge margins and per-step limits apply.

Supply a synchronous check of continued ownership and exact window focus
for this binding on every event. It must fail on reservation, focus loss,
other input or uncertainty. Never infer ownership from window metadata.
Quartz addresses a process. The two window fields alone cannot enforce
exclusive window delivery. Without independent isolation skip the gesture.

Supply 2–512 whole points starting on the chosen handle. The first presses,
each subsequent point moves with the button held, and the final point
also releases. No focus changes, global input, permission requests or
automatic retries. `denied` means no press was posted. For
`releaseUnconfirmed`, stop and keep the surface isolated for authorized
recovery. `posted` reports submission only. Verify the actual effect
independently.

Offline check on Mac — compile the library with
`tests/game_drag_mock.swift` using `swiftc` and run the resulting mock.
It exercises only the planner and an in-memory sink.

### Ordinary inventory, vendors and social actions

Use the matching `load(library,{ordinaryWorld:true})` client with
`ordinaryActions` or `worldActions` from `disposable/ordinary_actions.mjs`.
Use one receiver and one shared command sequencer. Keep exclusive control
of menu requests, quantity pages and vendor requests for that session.
The existing current-session and action authorization checks apply.

* Await `stackMenu(item)`. Pass its returned sequence to `stack(item,sequence)`
  or `unstack(item,sequence)` only for a returned option. Studio checks
  ownership, target lifetime, mapped type and label, enabled ancestry,
  range flags and server notification. The menu counter stops at 255 to
  avoid sequence reuse. Selection reports submission only.
* For a real Unstack prompt, inspect `quantityOffer()`, then explicitly
  call `splitQuantity(item,page,count)`. Only the subscribed input and
  enabled OK response are used. Some variants split without an input page.
  An unassociated page reports `associated:false` and is identified by the
  exclusive outstanding request and exact stock prompt. Use `dismissStack()`
  to discard local choices without sending anything.
* Supply `onObservation(event)` at construction for inventory membership
  and count changes, quantity prompts, owner status and plain system
  string IDs including inventory refusals. Inventory before/after values
  follow visible containment. Absence can mean lost visibility. Packed
  prose and unknown quantities remain unresolved. `readStatus()` returns
  observed bank, cash, group, inviter, performanceStart and performanceType.
  Missing fields are null. System messages have no guaranteed causal link
  to the most recent action.
* Await `vendorInventory(vendor,filters)` for a loaded, authorized vendor.
  The direct market request accepts list (selling, stockroom, offers or
  myOffers), category, exact, template within category, all/any text,
  min/max prices, includesFee and offset. Results include the matched
  page of listing headers and the server's more flag. Empty results alone
  do not establish access. No buy, sell or automatic pagination is involved.
* Await `invite(id)`, `join(observedInviterId)`, `watch(id)` or `listen(id)`.
  Use `perform(kind,selection)` with startDance, changeDance, startMusic,
  changeMusic, startBand, changeBandMusic, startGroupDance or changeGroupDance
  and the selected name. Flourishes use flourish or bandFlourish with
  an integer from 1 through 9. Use stopDance, stopMusic, pauseMusic,
  stopGroupDance, stopBand, stopListening or stopWatching without arguments.
  These return correlated command results. Check actual owner status
  independently for membership and performance effects.
* Call `await actions.perform('groupdance')` once for an intentional self
  participation toggle, including while performing. The host must authorize
  kind `groupdance`, actor, target `'0'`, empty params and sequence.
  This command is separate from starting, changing or stopping a dance.
  The return covers the matching queue reply only. Observe personal
  `onObservation` events of kind `system` with key
  `@performance:dance_group_on` or `@performance:dance_group_off` separately.
  These have no command sequence. The ordinary client has no independent
  readback of the participation setting. Keep it unknown and never retry
  a toggle on silence.

### End an exclusive ordinary pair group

Set `groupPartner` to the selected other actor ID and include it in
`peers` before the ordinary invite or join. Each receiver needs both
actors observed solo, the accepted formation command, matching group
IDs and a complete GRUP membership vector for just this pair. The first
member is the leader. A solo-leader baseline can accept one partner append.
Changed membership, lost visibility or a replaced peer invalidates selection.

Use the exact object returned by `actions.readPairGroup()` (null when
unavailable). Choose one sender across both sessions. The leader can call
`await actions.disband(selection)` or the other member can call
`await actions.leaveGroup(selection)`. The existing host authorizer must
check both current dedicated sessions and their matching pair selections,
and reserve one exclusive use across both senders. Check kind, actor,
partner, group, leader, membership revision, receipt order, sequence,
exclusive true, zero target and empty params. The stock command has no
server-side expected roster parameter. Keep membership exclusive during
dispatch. Each receiver consumes its local selection before sending.

The result reports only the sender's matching command queue response.
Observe each owner's own `readStatus().group` returning to `'0'` independently.
A disconnect or a missing peer supplies no proof of departure.

### Observe a refused ordinary container transfer

Use `actions.transferObserved(item,destination,{exclusive:true})` only when
the host has independently established that this is the sole container
operation with no earlier outstanding notice. Authorize the exact transfer
with observeRefusal and exclusive included. Omit exclusive when uncertain.

The result includes sequence, queue reply, notice and before/after snapshots
of the item, source parent, destination and visible direct contents.
`placed` requires the usual successful queue and containment observations.
`queue-rejected` preserves the command error without assigning it a cause.
`refusal-observed` requires a matching queue reply and one personal packed
container03 notice for the owner, unchanged observed values and exclusive
input. The notice carries no sequence and can lack a target. Without
exclusivity or with competing observations the status is `ambiguous`.
Snapshots report client observations only. Plain chat, another player's
notice and silence cannot establish refusal. An unresolved operation
requires further observations or explicit cancellation. A settled result
clears the pending action and leaves the World connected.

For split and automatic restacking, subscribe to `onObservation` before
initial inventory baselines and keep the same receiver after submission.
Track every inventory event by id. Inspect before.quantity and after.quantity
when present and use `readItem(id)` for the current visible value. Supply
matching tangible item metadata for subclass count fields. A new object
can appear with null quantity before its count arrives. A null after value
means it left the observed inventory. It does not prove a merge. No event
identifies a guaranteed final stack or directly links a new ID to a split.

### Owner containment and equipment observations

Feed the ordinary receiver from the original scene start. Use
`actions.readInventory()` to identify the unique ready inventory directly
parented to this actor by stock character inventory template, CRC or the
observed inventory slot. An unresolved bag returns null. Supply the
verified ID in current().inventory for later ordinary item operations.
`actions.readEquipment(id)` follows current owner links and reports
the observed parent and arrangement, matched slot names and available
arrangements for instruments and other owned items. Supply matching
itemInfo metadata or pass the ordinary client's stock assets object to
ordinaryActions or worldActions for ItemTemplates lookup. Missing metadata
leaves slots unknown. A possible arrangement does not establish equipment.

With matching assets, `actions.readCustomization(id)` reads the current
owned or equipped item's replicated tangible view 3 field 6. Supply
`itemInfo` marking tangible subclasses for tags beyond stock TANO, WEAP
and resource containers. The result includes actor, id, lifetime,
parent, baseline, receipt order and values keyed by installation variable
name without a leading slash. For example, check for an own property
`private/index_color_blade` or `private/alternate_shader_blade` to distinguish
a supplied zero from an omitted value. A null result means no current
owned receipt. Null values indicate an unreadable payload or mapping.
With the verified inventory set, `onObservation` emits `itemCustomization`
before and after snapshots, including loss. These are persisted variable
values only. They do not establish tuning, damage or rendered appearance.

`actions.readLocation()` reports the received parent and source. A loaded
cell baseline supplies the cell ID and index. Its observed parent identifies
the building when loaded. A parent change invalidates the previous pose
until a position is observed in the new frame. A nonzero parent ends an
outstanding exterior step without disconnecting the observer. The stock
client supports local movement within known rooms. It lacks an exterior
terrain and portal crossing path and guaranteed owner motion confirmation.
This interface neither invents a crossing nor treats a submitted step as
evidence of entry.

### Ordinary participant observations

For local observation, pass an authorized `peers` array of decimal actor IDs
and optional `onPeer({subject,observation})` to ordinaryActions or worldActions
before scene start. Use `readPeer(id)` for a snapshot. Null means unavailable.
Object destruction, hidden actors and receiver close invalidate observations.
Parent changes discard incompatible positions. Cell and building require
loaded objects. Group, performanceStart and performanceType are replicated
CREO fields. Zero is distinct from unknown. Equipment lists only visible
separately replicated slotted children. Missing children cannot establish
an empty outfit. These observations do not establish playback, continuous
visibility, exact ground contact or accepted movement.

When independent visibility is incomplete, import `participantObservations`
from `disposable/participant_observations.mjs`. Construct one per authorized
pair with `{actions,assignment,self,peer,current,send}`. The trusted host
derives both endpoints from one current ordinary participant assignment.
Each has actor, session, attempt and an optional ordered items list of
approved object IDs. Use unique opaque session IDs for each connection.
The synchronous current callback receives assignment, self and peer and
must confirm both exact live members, their driver ownership, session
continuity, freshness and allowed items on every operation. Return true
only on confirmation. The host supplies an authenticated ordered channel
and synchronous send(frame) returning true only on accepted delivery.

Call publish() for an explicit local sample. Pass authenticated peer frames
only to receive(frame). read() returns the last accepted sample or null.
Call lost() immediately on transport, membership or session loss. A gap,
replay, wrong scope or invalid data invalidates that adapter. Never recreate
it for the same session to reset sequencing. Silence cannot establish current
activity. Peer frames carry only the selected IDs, routing scope, sequence,
observed scene and pose, cell, group, performance and the equipped slots
of approved items. No profile files, balances or commands are exchanged.

### Direct vendor filters and registration

On the ordinary receiver, `vendorInventory(vendor, filters)` accepts selling
list `conditions` and `match` (all, any, notAll or notAny). Each condition
needs an unsigned attributeCrc from the matching game data, a boolean
required flag and a comparison. Use int or float with min and max, or
equal, notEqual, contains or notContains with a printable ASCII value
(up to 128 characters). The client accepts up to 255 conditions.
The vendorSent observation carries the immutable request including requestId
and filters once local send accepts it. The promise resolves on the matched
list reply. Submission alone says nothing about server filtering.

For an ordinary owner, await `vendorMenu(vendor)`. Only an enabled Register
notification under Vendor Control permits `registerVendor(vendor, sequence)`.
Use the fresh menu immediately under exclusive control. The stock wire
selection shares a number with Unregister and has no state precondition.
Read `vendorCategories()` on the vendorCategories observation and explicitly
call `selectVendorCategory(vendor, page, row, label)` with the offered index
and exact string ID. Both submissions report dispatch only.

Use `await planetMap()` with exclusive ownership of the map request stream.
The stock reply identifies the planet only. Inspect static, dynamic and
persist rows by object ID for numeric category and subcategory, flags,
display name and map coordinates. The game filters visibility and may
update asynchronously. An absent row does not prove deregistration.

### Optional tutorial start and personal text

For an explicit Create, set `request.settings.useNewbieTutorial` and the
independent `authorization.useNewbieTutorial` to true. The host must confirm
tutorial availability on the selected galaxy, include `'tutorial'` in
`authorization.availableScenes` and check the selection in `current`.
Omit both options for the existing regular start. Only the regular start
requires permission to skip the tutorial. All ordinary account, roster and
character checks still apply. Modify has no tutorial choice.

The creation receipt and private handoff carry the explicit selection.
Read `observation.read().scene` from the initial bound World after the owner
baselines arrive. A tutorial request verifies only with a matching actual
tutorial scene and the usual character checks. A server can ignore the
request. A mismatch retains the observed scene and does not retry creation.

Pass `onPersonalText({actor, scene, text})` to `ordinaryActions` or
`worldActions` to receive plain personal ChatSystemMessage text in memory
during the current ordinary session. This excludes player chat, broadcasts,
out-of-band prose and string IDs. The existing system observation handles
string IDs. Studio does not log the text.

### Remote city house packup

Call `await actions.remoteCityHousePackup()` explicitly on an authorized
ordinary World. This sends one no-target command with empty arguments.
The host authorizes kind, actor, sequence and crc. The promise adds wait,
result and detail from the owner queue reply with the matching sequence.
The queue reply itself carries no command CRC.

Attach `onObservation` before sending. A commandTimer observation has
actor, sequence, crc, flags, matched and values. Each present phase carries
current and maximum, including zero. Cooldown phases also carry groupCRC
and a name when recognized. A matching owner sequence and command CRC
sets matched to true. Independent city_house_packup group updates with
zero sequence and CRC have matched false. The receiver continues observing
after the queue reply until the session ends or another explicit packup
supersedes the selection. Neither timers nor queue replies establish a
change to a structure. There is no automatic follow-up.

### Reading owner item attributes

On the original ordinary receiver, call `await actions.requestItemAttributes(id)`
for one currently owned object. Supply the current inventory ID and stable,
unique World session in `current()`. Keep only one reader for that item,
including any stock inspection UI. The host authorizes requestItemAttributes
with actor, sequence and item. The implementation uses the pinned client's
getAttributesBatch refresh. An observed result requires a new object-specific
attribute packet and a successful owner queue reply. The packet has no
request sequence, so an unsolicited same-item update cannot be distinguished
from a solicited reply. A repeated revision is possible for a fresh read.

The result includes the original template, available asset path, lifetime,
parent, arrangement, observed quantity and prior revision in item. The sample
contains raw ordered rows, revision, staticName and the latest serverTime
sample. Instance replies normally leave staticName null. A static definition
reply alone cannot establish an item's identity. Keep time fields such as
`storyteller_time_remaining` in their original representation.
`actions.readServerTime()` returns the latest actual game seconds as a decimal
string and starting epoch when supplied. It does not extrapolate to the
item's expiry. Missing measurements remain null.

A change, disappearance, ambiguous update, older revision or rejection
does not return usable attribute rows. Continue observing inventory events
for parent and stack changes. SceneDestroyObject means removal from the
receiver. It gives no proof of a merge or permanent destruction.

### Targeted basic attacks

Use the same ordinaryAbility host and receiver described above. For one
explicit target call `await ability.basicAttack(commandName, targetId)`.
Provide effective command rows with commandCategory, scriptHook, target,
validWeapon, invalidWeapon, addToCombatQueue and cooldownGroup alongside
the ordinary permission fields. Only matching player meleeHit, saberHit
and pistol, rifle and light rifle rangedShot variants support an empty
characterAbility. Base rangedShot still requires its live grant. A complete
ordinary owner command map, host approval of the selected target and stock
game checks remain required. No skills or procs are granted.

Impact events report the selected defender, action ID, action name CRC,
defense and reported damage amount. Combat events include selectedPair,
raw damage fields and types when present, attack string ID, proc flag,
explicit procMessage and supported damage-over-time tick prose. Flytext
and prose retain emitter and dot flag. Queue sequences do not travel on
these observations or Action pool changes. Name and target matches alone
cannot establish which activation caused an effect.

For existing owner progression readback use `actions.readCharacter(observation,
options)` with the bound World observer and matching profession catalog.
Inspect level, profession, roadmap, the expertise root in skills, ranks
and learned. Free points are derived from matching level and rank tables.
Missing skills or unmatched data cannot establish a balance.

### Page, broadcast and communication observations

Pass optional callbacks to ordinaryActions or worldActions. `onDelivery`
receives ordered broadcast flags, literal text and raw prose bytes or a
comm with chronicles, taunter, appearanceCRC, prose bytes, sound and
duration. The recipient is the bound World actor. CommPlayerMessage
contains the taunter ID, with delivery to recipients handled by the game
connection. Use one receiver and keep these payloads private.

`onPrompt` receives page creation, update and closure in receiver order.
`readPrompts()` returns the latest observed open pages, including page,
order, actor, template, associated object, location, range and ordered
commands. Unknown layouts have null view. Script owner is absent on the
wire. A null view cannot authorize a selection. Use the callback for the
full stream of updates. Client-local dismissals outside this reader need
exclusive coordination by the host.

Call `guildWaypoints()` or `cityWaypoints()` for the empty-argument
command. Inspect actual registry group, view.rows and view.buttons
independently of the queue result. Use `downloadWaypoint(page, order, row)`
for an enabled Download. All indices are zero-based.

For Options, supply an unchanged current().session and call
`waypointOptions(page, order, row, exactRowText)`. Inactive rows require
the separate management control because ordinary OK can download directly.
Wait for a fresh singular waypoint page with matching origin. Inspect
its offered rows and authorize exactly one of `travelWaypoint`,
`activateWaypoint` or `deactivateWaypoint` with the new (page, order, row).
The original selection and each decision are separately authorized. No
deletion is supported. The stock script has no further confirmation page.
Use the received system response, a fresh registry list or independent
arrival observations to check results. Row coordinates are display values.
No server serial, expiry, permission or travel success is inferred.
Arrange expected scene changes separately before travel.

### Explicit object interactions

Use `readObject(id)` for the current replicated lifetime, template,
pose, parent, loaded cell and owner location. Range is geometric distance
between last observations in a common frame. Only the server can establish
actual reachability. Await `objectMenu(id, optionalQuestCrc)` to obtain the
target snapshot, current menu sequence and entries including parent chains,
notify, enabled and outOfRange. Pass the selected entry's item number to
`useObject(id, sequence, item)`, `learnSchematic(id, sequence, item)` or
`addRelic(id, sequence, item)`. The latter two require the owned object and
matching server labels. Add uses one relic. External Use requires common
coordinates within six meters. A changed snapshot invalidates selection.
Ticket terminals can report a separate ticketPurchaseMode observation
with planet, point and instant. No ticket purchase is automatic.

`actions.readSkillState()` reads the current owner's `workingSkill`
(PLAY8 field 8) and `skillTemplate` (PLAY3 field 11) independently.
Each available field has value, source, field, baseline, order and revision.
An empty string is an explicit value. Null indicates an unavailable view
or field. The optional `onSkillState` callback delivers each field receipt
with actor, player and key once owner identity and baselines are ready.
Order is the original receiver order. Revision counts receipts of that
field within the receiver, including repeats. The game supplies no scalar
revision. Level, acquired skills and experience never fill either field.

`readQuest(unsignedCrc)` and `readExperience(name)` project one owner
journal entry or XP count. A null result indicates unavailable data. A
null value within a revision indicates absence from that map. Active and
done fields are raw task masks. The caller supplies the matching game keys.

For a current owner journal entry, `readQuestRewards(name)` takes the
relative quest name without extension. Its `definition` uses matching
`datatables/questlist` assets and preserves ordered inclusive and exclusive
loot slots, counts, source path and SHA-256. Missing or unreadable assets
leave the definition null. Local definitions do not prove delivery.

`onGameEvent` reports the owner's `questCompletionRequest` with its CRC.
With a current session, `worldActions` reports `questCompletionSent` via
`onObservation` for a matching completeQuest packet accepted by that
peer. An empty selection records an explicit empty argument. This observer
does not submit a choice or see sends from another client. Check
`readQuest(crc).value.reward` independently for the journal award flag.
It does not identify an inventory item or attribute an award to a send.

### Direct credit listings

Import `vendorAttributes(client, header, table)` from ordinary_vendor.mjs.
Supply matching SharedObjectTemplate.h and advanced_search_attribute.tab
source text. The function returns category enum IDs and effective attribute
names, aliases, data types and CRCs with inheritance and exclusions.

Use an exclusive ordinary vendor session. After a fresh selling query,
call `await purchaseListing(vendor, requestId, itemId, row.highBid, 'credits')`
only for the chosen active immediate listing. The stock highBid includes
sales tax. Both bid fields carry that exact total. The game can deposit cash
to cover a bank shortfall. The host must authorize that behavior and the
exact row. The native bid has only item and amounts, with no listing version
or seller precondition. Avoid concurrent relisting.

Only the original successful reply object permits a separate authorized
`await retrieveListing(receipt)` at that same vendor lifetime. Both replies
include numeric result and independent before and atReply balance samples.
Observe inventory changes and later readStatus updates separately. Neither
reply proves item arrival or a specific balance change. No automatic retries.

### Additional owner observations

Include `disposable/ordinary_player.mjs` alongside `waypoints.mjs`. Attach
the ordinary receiver before the scene. After the actor and its attached
PlayerObject finish baselines, `readPlayer()` returns the following observations.
Missing or discontinuous views return null independently.

* `gcw` contains points, kills and lifetime totals (64-bit points as a decimal
  string). `rank` includes progress, faction maxima and actualCalcTime. The
  next calculation timestamp is server-only.
* `drafts.rows` contains serverCRC, sharedCRC and grant references. Check
  actual item containment and attributes separately for consumption or uses.
* `pet.id`, `pet.commands.rows` and `pet.toggled.rows` preserve the current
  pet field and ordered bar strings. A command label supplies no training,
  device binding or activation proof.
* Call `readCollection({slotIdIndex, beginSlotId, endSlotId, counterTypeSlot})`
  with the matched CollectionsDataTable slot metadata (boolean counter flag).
  A bit slot uses the first bit. Counters use the inclusive range. Native
  out-of-length bits read as zero only with a complete observed BitArray.
  Use `readCollectionCoverage(slot)` for the same numeric value plus
  `bitLength`, `coveredBits`, `zeroFilledBits` and `coverage` (full, partial,
  outside or missing). Missing data has null counts and value. Only a full
  range with value zero establishes that every requested bit was supplied
  as zero. A supplied empty vector has bitLength zero.
  These values do not identify a grant source or remaining eligibility.

`readStatus()` and status changes also expose weapon, lookAt, intendedTarget
and guildId. `onObservation` reports an owner-targeted `guildResponse` when
received. This is a single response, without a roster subscription.
The optional `onCommandTimer` receives all owner CM_commandTimer records,
including both group CRCs when present. Preserve zero fields. Correlate only
when independent command and sequence evidence exists. Read current values
again on a new World after reconnect. No prior snapshot carries over.

### Ordinary World event stream

Pass `onGameEvent(event)` to ordinaryActions or worldActions. Its order
shares the incoming packet counter with onDelivery and onPrompt. Use only
within one receiver lifetime. Keep personal payloads private.

* `locationEffect` reports the received PlayClientEffectLocMessage effect,
  planet, position, cell, terrainDelta and label. The packet lacks caster,
  rank and impact linkage. Use onImpact for separate animation actionId,
  weapon and actionNameCrc observations. ordinaryAbility.read().weapon
  records CREO6 weapon at dispatch for learned and basic actions. A queue
  response does not bind proc or tick observations to that activation.
* `system` preserves nonbroadcast ChatSystemMessage flags, literal text and
  raw prose bytes. This includes received string IDs for refusals, fishing
  and notifications. Observe offered fishing pages via onPrompt. Server
  tick state, bait loss causes and device identity require explicit data.
* `musicFlourish` reports the actual subject and index for the owner or a
  visible member of the supplied peers array. Read performance fields
  separately. No shared action identifier links this to effects on peers.
* `showLootBox.rows` preserves owner loot display IDs in delivery order.
  `staticLootItemData.rows` carries the original flattened strings.
  Neither supplies the group's distribution history or grant provenance.

Conversation vendors using showInventorySUI can open a container via a
queued command. Other scripts build token selections. Neither provides
a general credit purchase bound to a seller, enabled page row and exact
price. Do not use the direct listing API on those offers.

### Target selection, task counters and weapon conversion

Include `disposable/ordinary_selection.mjs` in the ordinary receiver.

* Use `selectLookAt(id,lifetime)` or `selectIntended(id,lifetime)` with
  the caller-selected live readObject result. Each submits one native
  controller. `readTargets()` reports independent actor target updates.
  The object is null if its lifetime could not be established at receipt
  or has since changed. A target field carries no permission or mark result.
* `onObservation` kind `questCounter` delivers each owner task message
  with order, quest, task, source, value and maximum. CRC uses the exact
  ASCII name as in QuestManager. Check that name against the matching
  quest list for asset identity. Journal shows the current PLAY row when
  supplied. Difference is a net change for the same name, source, task,
  maximum and present journal revision. It cannot count individual awards.
  Missing rows and counters give no completion proof.
* After objectMenu use `convertWeapon(item,sequence,entry.item)` only on
  the offered enabled conversion root of an unequipped inventory weapon.
  For an owned unequipped armor piece use `convertArmor` with the same
  arguments and its own notified armor root. Check `conversionOffer()`
  after page processing and authorize the expected source (convertArmor
  or convertWeapon). Use `cancelConversion(item,page,order)` to decline.
  Only an associated
  matching input page allows a separately authorized destructive
  `confirmConversion(item,page,order)`. It submits the stock deconstruct
  text once. No automatic response, learning or retry. Observe server
  notices, item loss, attributes and schematic grants independently.

### Indoor target controller

Use `objectMenu(id)` separately for each selected object in the actor's
current observed building or ship cell. On the owner's server-offered
Place root call `placeController(id,sequence,entry.item,cellId)`. The
controller must already be placed in that cell. On the selected NPC's
own Report Combat Data root call `reportCombatData` with that NPC's
arguments. Authorize the exact object, cell and lifetime for each. These
submit once. The game checks owner and containment for placement.
Neither the common menu number nor matching templates link an NPC to
a controller. Observe later reports and object changes independently.

### Ordinary survey tool

Include `disposable/ordinary_sampling.mjs`. Use objectMenu and useObject on
the owned tool. `readSurvey()` returns the current ResourceListForSurveyMessage
with tool, lifetime, order, surveyType and ordered rows. Only on a fresh
offer, call `requestSurvey(tool,order,resourceId)` or
`requestCoreSample(tool,order,resourceId)` for one explicit row. Both submit
the stock name to the observed tool. Duplicate names are ambiguous. Each
request consumes the offer. Keep this receiver exclusive to one sampling
loop. The game sends no loop identifier.

Inspect `readSampling()` and independent system messages. While crouched
after queue acceptance, `stopSampling()` explicitly submits stand. A queue
response alone cannot confirm cleanup. Check for the subsequent observed
departure from crouch and the personal survey cancellation notice.
Attack cancellation is separately labeled. Without a notice, loop cleanup
remains unconfirmed. No automatic answers to sampling prompts or repeats.

`readPools()` and ordered `onObservation` pools updates expose Action
and Mind at replicated revisions. Missing entries are null. Regeneration
and costs can share one update. Read `resourceQuantity` and `resourceType`
on observed RCNO inventory rows separately from ordinary stack quantity.
These changes do not carry a source command ID.

### Stock Storyteller seller quantity

Include `ordinary_seller.mjs`. Use a single assigned World and exclusive
session. Supply current().session and the original World instance. The host
must independently bind the seller lifetime, active session, matching server
item table, localized strings, current row and price in authorize for both
calls. The server retains the selection privately and reads price again.
A page association alone cannot prove who owns the script.

1. With the current list window and readPrompts page, call
   `chooseSellerRow(world,window,{seller,lifetime,page,order,row,reference,unitPrice,maxCharges,title,promptPrefix})`.
   Use the zero-based row, static item reference, matched localized title
   and exact localized token_how_many_charges prefix. Only per-unit offers
   with multiple charges qualify. Keep the returned listing object.
2. On the actual new stock input window separately call
   `sellerQuantity(listing,window,page,order,count)`. It validates the
   associated prompt, maximum, selected title and offered OK event and
   uses the same World pageEvent. It consumes the choice before sending.
   The total is the authorized amount, with no server price lock.
3. Observe cash and bank updates independently. For an actual owner
   `personalProse` observation with storyteller/token_purchase_complete,
   compare roles.actor.id with the actor and roles.target.id with the
   delivered inventory object. Verify current lifetime, staticName via
   requestItemAttributes, and readItem quantity. No listing ID travels
   with this notice. Neither submission nor balance change proves delivery.

### Owner progression and client asset measurements

Include `ordinary_creature.mjs` and `equipment484.mjs` when packaging
ordinary actions or abilities. `readBuffs()` returns the current complete
owner buff revision, with CRC, raw endtime, duration, caster, value and
stackCount. An unsupported or broken stream returns null. `readStatus()`
adds raw pvpFaction, pvpType and inCombat. `readPlayer()` includes skillTitle.
These do not establish target hostility or attack permission.

Pass `collectionFirstKeys` with exact server-first keys from matched game
data. `readCollectionFirsts()` and `onObservation` kind `collectionFirsts`
report the latest received CollectionServerFirstListResponse for this
World. Disabled observation returns null. Before a response the status is
`missing`. Only a complete list supplies selected rows with `discovered`
(list membership), `claimTime` and `sameClaimant`. This last field compares
available IDs for that key across consecutive complete receipts in the
same session and cluster. Null means no comparison. No claimant name or
ID is returned. Use `previousOrder` to locate the compared receipt.

Status `unchanged` requires another complete receipt with matching version
and selected claims. A new version gives `complete`. Incomplete, malformed
or conflicting packets give `partial` with null rows. This passive observer
sends no requests. The server may omit a reply to a matching version.
Silence and personal progress provide no evidence of a server first.

Pass optional `collectionSlots` (matched readCollection descriptors) and
compare `readProgress()` on the same authenticated actor after reconnect.
Each receiver starts fresh. Progress observations include ordered before and
after snapshots for GCW and selected slots. Each snapshot includes both
`vectors` with their slotIdIndex, bitLength, baseline flag and receiver
order. Each selected slot includes its own coverage. The order records
receipt in this session, even when the value stays constant. Early PLAY3
observations wait for verified owner and actor baselines. Above 128 queued
pre-readiness frames the view becomes unavailable. PLAY8 journal data is
independent. No collection change establishes item destruction.
Use matched collection thresholds
for completion. `readQuestFlags(legacyQuestId)` reads a numeric bit index
and returns active, completed and the separate raw currentQuest field.
Only use IDs with a verified legacy mapping. A CRC belongs in readQuest.
Neither absent journal data nor an unrelated flag proves a hidden quest.

For optional provenance, import `observedAssets` from ordinary_assets.mjs.
Pass `await observedAssets(library,dataRoot,clientRoot)` as the same assets
instance to World and ordinary actions. `readTemplate(id)` resolves that
loaded object's current template and SHA-256. The measured loader identifies
the winning data file, loose client file or archive for this read. The stock
loader alone leaves the origin unknown. Use measuredFile on trusted matched
localization asset names for the same resolution. Keep roots and payloads
local. This does not establish server content, cached renderer state, region
residency, collision, or effect visibility.

### Owner missions and crafting observations

Include `ordinary_work.mjs`. `readMission(id)` reads a currently contained
MISO object with complete view 3, observed lifetime, parent, status, type,
title and description references, locations, target fields, listed reward
and waypoint. Containment is required. A mission listing or reward value
does not prove acceptance, completion, payout or pet credit.

`readCraftSubmission(packet)` decodes an original outgoing owner fill
(263) or empty (264) slot packet supplied by the authorized client.
It sends nothing. Match against `onObservation` kind `craftResponse`
using the same receiver, request and unique outstanding byte sequence.
Responses retain code 268 (craft), 275 (experiment) or 446 (next stage)
and the numeric result. Do not correlate after loss or sequence reuse.
Check inventory, attributes, XP and draft changes separately. A response
alone cannot prove component consumption, return, reload or output uses.

For a verified bare-cost Storyteller row use **purchaseSellerRow** with
`(world,window,{seller,lifetime,page,order,row,reference,unitPrice,maxCharges,purchaseOnSelection})`.
Selection itself purchases. The authorized host must confirm maxCharges
is one or explicitly verify purchaseOnSelection from the matching handler.
This uses the same one-use seller session and never enters the quantity flow.
For a verified one-charge row with a unit suffix, use the same method
with maxCharges 1 and additional selection fields `unit` (prop, npc or
holoshroud), `title` and `rowText` (exact expected localized window
strings), `currency` (credits) and `token` (current window token).
Require matching effective item data and independently verify the offered
row and title before authorization. A blank max_charges uses the table
default, which can exceed one. The suffix alone never establishes a
one-charge listing. The holoshroud wording is specific to item_costume_kit.
The approved listing includes raw, rawTitle and the localized values.
Verify inventory and debit separately.

For set_bonus/vendor_item_purchased only, personalProse preserves
`roles.target.text` as the exact UTF-16 literal or null for no text.
IDs remain separate. No other role literal is copied by this decoder.

### Explicit item confirmations

`cancelConversion(item,page,order)` uses the current conversionOffer and
only its enabled Cancel subscription. It sends no deconstruction text.
Observe actual notices and the original inventory separately. A window
closing does not establish cancellation.

For an owned collection entry call `consumeCollection(item,sequence,entry.item)`
on the enabled, notified SERVER_MENU3 root labeled @collection:consume_item.
Inspect `collectionOffer()` after the server response. It preserves the
item lifetime, title and exact prompt, including nonconsuming and quest
variants. Only a separately authorized `confirmCollection(item,page,order)`
can submit the live Yes response. An absent association blocks selection.
Observe inventory quantities, readProgress and any reward independently.

### Observed equipment outcomes

`await equipObserved(item,arrangement,{exclusive:true})` is an optional
alternative to equip. Supply exclusive only when the authorized host owns
the equipment action stream. The response preserves actor, queue sequence
and reply, observed refusal ID and before/after item and hand snapshots.
Unknown slot mappings are listed separately. Only a matched item-specific
weapon, armor or conflicting equipment notice and unchanged state can give
refusal-observed. Unattributed errors or conflicting observations give
ambiguous. These notices have no native command sequence. A queue rejection
is separate. Queue acceptance by itself keeps the operation pending.

### Authored player quests, GCW groups and buff clocks

Include `ordinary_records.mjs`. Use `readPlayerQuest(id)` on a current
owned PQOS object. Verify the template, item attributes and lifetime.
Task data, current and maximum counters and status are joined by zero-based
native vector index. Missing or unequal vectors yield null. This is separate
from the journal and questCounter messages.

`readGcwShare(group)` requires the exact matched GCW group name from game
data. It reads this galaxy's Imperial percentage from the current GILD.
Only an independently verified planet mapping identifies a planetary group.
historyTime is the latest matching history sample in Unix seconds when
available. The current percentage field carries no timestamp.

For `readBuffTime(crc,celestial)` supply the matching BuffManager celestial
flag. True uses the last ServerTimeMessage, false uses replicated played
time. secondsAtSample is raw expiry minus that sample and may be stale.
An absent clock yields null. Permanent buffs have a separate flag.
Compare buffs observations for application and removal. No removal cause
is implied.

### Ordinary conversation quotes

On the original receiver, onObservation kind `npcProse` supplies the
speaker id, visible lifetime, startOrder and packet order. Each row
retains message, position, digitInteger, digitFloat and zero-based choice
(null outside response lists). Keep each revision. Missing, malformed
or unsupported prose provides no quote. An integer alone has no currency
or treatment semantics. Use the current stock conversation window's
speaker, token and choices. After authorization retain the chosen index
and submit `world.action({kind:'respond',token,index})` once. Pending
only records submission. Observe subsequent lines, wallet and buff
changes separately. None establishes the cause of removal.

### Ordinary guild offers

Use `readPrompts()` and `onPrompt` for separate pages, orders and
server closures. On a stock enabled Request Membership page call
`requestMembership(page,order,exactTitle)`. The guild ID that receives
the request is server-side. Independently on the recipient World inspect
a stock `letter` header, explicitly read it via
`world.action({kind:'read',id})` and compare the returned non-header
letter ID, sender, subject and body. Do not infer routing from a title.

For a fresh objectMenu use `permissionList` or `editGuildMessage`
with (terminal, sequence, entry.item). Both require the matching notified
action under Guild Management. Inspect raw prompt commands for unsupported
tables. Missing notification settings remain unknown. Authorize only the
current leader's own edit and call `saveGuildMessage(page,order,text)`
on the matching input. The host must confirm current authority and keep
page use exclusive. Reopen and compare view.value separately. A submission
is neither a receipt nor a persisted value.

### Ordinary NPC stock quotes

On an exclusive receiver use `await requestTokenQuote(item,seller)`
for a visible preview in the seller's npc_only container. This needs
the actual parent chain, matched templates and a current session.
Inspect status, sample revision, staticName and the exact localized
cost. A missing or ambiguous cost cannot be purchased. Use
`discardTokenQuote()` on any loss of access or offer context.

Request a fresh `objectMenu(item)`. Only an enabled server-notified root
ITEM_PUBLIC_CONTAINER_USE1 is supported. **Selection spends funds**.
After explicit authorization use
`confirmTokenPurchase(item,sequence,entry.item,{prefix,tokens,credits,creditSuffix})`.
Provide the matched vendor_sale_object_justify_line prefix, ordered
tokens as {key,label,count}, explicit nonnegative extra credits and
the localized vendor_credits suffix when applicable. The host must
verify the active stock handler, seller, exact localization and unique
denomination mapping. The quote carries display names only. Studio
compares the complete quote and consumes the offer before sending.
There is no price lock, second server confirmation or automatic retry.

For each independently observed owner object, requestItemAttributes
now includes stack.key and count when named, or boxCounts for replicated
heroic token box entries. Preserve exact static keys across snapshots.
Missing counts remain unknown. Observe inventory, wallet, refusal and
delivered object independently. A listed cost cannot prove the actual
discount or debit. Partial inventory cannot establish a total.

### Recipient observations

Include ordinary_mail.mjs. With optional onMail, retain the original
header object on this session. Call selectMail(header) before the
separately authorized stock read action. Studio never requests mail.
Only the matching returned body emits header false with original, order,
body, raw out-of-band bytes and ordered rows. Unsupported packing leaves
rows null. Preserve privacy and use the actual key and arguments to
interpret any standings. Header and body status can differ. Packed
spam guild_member_login and guild_member_logoff also retain the literal
personalProse roles.target.text.

equipObserved includes notices in receiver order up to settlement.
Prop skill and combat messages without an item link stay ambiguous.

### Explicit ordinary Bio-Link

Verify the owned item with requestItemAttributes and inspect its bio_link
row. With exclusive page and input ownership, call
`await requestBioLink(item,arrangement,{exclusive:true})`. This sends
an ordinary equip request and can equip an already linked item. Only
status offered permits a separate `acceptBioLink(item,page,order)` or
`declineBioLink(item,page,order)` from offer. Preserve prompt for its
raw commands. An unassociated stock page (object zero) requires the
same exclusive transfer, matching receipt and single exact prompt.
A stale or competing page invalidates the choice. No answer to further
faction spending prompts is automatic. Compare actual Examine rows and
containment again. A reported owner name alone does not identify an ID.

### Called companion

Use readPlayer().pet for the current native PLAY link. readCompanion()
returns only that visible creature's current lifetime, posture (14 means
dead), replicated faction and health fields, CREO buff rows and monotonic
sample age where available. Use serverClock only for known celestial
effects. No beast played-time clock or persistent death marker is inferred.

After objectMenu(device), explicitly call storeCompanion or recallCompanion
with (device,sequence,entry.item). Both require current owned containment
and the matching enabled server-notified root label. The stock handler
toggles based on live state. Authorize only the exact device and action.
Check later device attributes, menu and PLAY link separately. Neither
the menu nor disappearance proves a specific creature was stored, and
the device-to-creature mapping can remain unknown.

### Mission and tool observations

readMissionSubmission(packet) decodes an existing owner list or accept
request. Match onObservation missionAcceptResponse by mission ID and
sequence on the same session. The server reports dispatch of the grant.
Observe missionChange, readMission title, label, customLabel, status and
parent separately. The native list response is deprecated. Compare status
events and readStatus cash and bank separately from listed reward.

An enhancement module uses ordinary transfer into an eligible owned
reverse engineering tool. Inspect personal onGameEvent system messages
and inventory updates, including disappearance, separately. A successful
module notice precedes deferred destruction. Verify the tool and output
with requestItemAttributes. crafting exposes raw qualityBonus,
stationModifier and powerBitPower when present. Server maxStat uses
private input modifiers and is unavailable through this interface.

### Mounted draft preview

Include ordinary_drafts.mjs and supply the matching assets loader.
readDraftPreview(serverCRC,sharedCRC) requires the actual PLAY draft
pair and a mounted shared template. It returns ordered name, experiment
and integer min/max rows with the supplying files and digests. Only
SDSC 0003 fixed and range values with resolved inheritance are supported.
Missing bytes, relative changes or unsupported layouts yield null.
These are template bounds. Display filtering and actual output may differ.
The separate slots array preserves shared ingredient names and hardpoints
in template order. For the same learned mounted pair authorize
`await api.requestDraftSlots(serverCRC,sharedCRC)`. Use one exclusive
receiver with no parallel draft queries. The returned queue is matched
by sequence. The stock response echoes only the pair on the actor.
response.slots contains ordered name references, optional flags, options
with ingredient, numeric type and amountNeeded, and component hardpoints.
A rejected queue has null response. Grant references do not measure uses
remaining.

### Ordinary incubator

Include ordinary_incubator.mjs. Start from an actual owner incubatorStart
observation or readIncubator(). Keep the original order, station lifetime
and sessionNumber. No station is opened automatically.

* selectEnzyme(order,slot,id) changes only the local choice. Slots 1–4
  require owned, visible shared enzyme templates 1, 2, 1, 3 respectively.
  Pass null to clear one slot.
* After selecting slot 4 call await measurePurity(order) for an actual
  attribute request and queue reply. Missing enzyme_purity blocks commit.
* Explicitly authorize cancelIncubator(order) or
  commitIncubator(order,{source,palette,temperature,nutrient,totals}).
  Supply the matching stock SwgCuiIncubator.cpp bytes as source for its
  distribution table. Supply the actual mounted index_color_1 range as
  palette {template,min,max} with exclusive max for the offered creature.
  Both gauges use 0–10. Totals are the six final checkbox counts in
  survival, beastial resilience, cunning, intelligence, aggression and
  hunter's instinct order. Stock initial values, family points and all
  four distinct current items are checked before commit.

Keep exclusive station and UI control throughout. The authorizer must
verify current station access and palette data. A commit may consume
items. The native packet sends the station ID without a session number
or correlated completion acknowledgement. Local order binds the
submission only. Check inventory, custody and station results separately.
For offline commit coverage set STUDIO_INCUBATOR_SOURCE to that source file.

For public NPC stock use requestTokenMenu(item) after requestTokenQuote.
Supply matching assets. The verified shared_npc_only parent uses
container_name/npc_only_buy_box_use1 from the stock localized table.
Authorize requestTokenMenu only for the current public stock chain. Its
request puts notified Buy before Examine. Only the actual returned
enabled notified root with the matching label can be confirmed via
confirmTokenPurchase. No purchase follows automatically.

### Guild rank workflow

Include ordinary_ranks.mjs. Use one exclusive current guild window.
The host supplies current session, guildMemberName and independently
verified boolean canEditRanks to current(), and authorizes each action.
The guild ID must be replicated. Start from an enabled notified entry
under Guild Management via objectMenu(terminal).

* rankSummary(terminal,sequence,entry.item) opens the summary. Read the
  current readRanks() page, order, columns and rows. rankMembers(page,
  order,row,rankLabel) uses the offered Add/Remove Members action with
  otherPressed true. It never toggles Show. On the resulting members
  page addRankMember(page,order,row,memberName) requires an Add row.
* rankList(terminal,sequence,entry.item) opens an independent membership
  matrix. Read the actual rows again after any operation. Only displayed
  columns are available. An ordinary member without rank management
  may use ownRanks(page,order,row,memberName) on their own row and
  removeOwnRank(page,order,row,rankLabel) on the subsequent held list.

Use zero-based original unsorted logical indices and exact unique labels.
Inspect closures via onPrompt. Do not mix local UI changes or concurrent
guild windows with this workflow. A submission or summary preference
does not establish a membership change.

### Passive combat and visible character observations

Load `disposable/ordinary_impacts.mjs` alongside ordinary_actions and
ordinary_ability. Supply `onImpact(row)` to ordinaryActions before scene
entry. This sends nothing. Only rows involving the current actor are emitted.

* `impact` gives the animation actionId, actionNameCrc, attacker, target,
  defense byte, effect, hitLocation and damageAmount per defender.
* `combat` gives the separate combat spam record, including raw world
  attackerPosition and defenderPosition together (zero vectors may be
  defaults), critical, glancing, proc and available damage.finalDamage
  and defense fields. Missing hit linkage, threat, modifier attribution,
  bypass and removal cause stay unknown. The animation ID is independent
  of command sequence. Never join messages just by arrival order.
* Both include scene, receiver order, visible lifetimes when known and
  the latest owner modifiers and buffs. Use independent `onObservation`
  buff events to track revisions. Observed modifiers need not have applied.

For a configured visible peer, `readPeerStatus(id)` returns the original
peer view and latest owner location and status together. poseOrder and
fields such as level, posture, group, pvpFaction, pvpType, inCombat, lookAt
and intendedTarget carry receiver order where observed. Missing fields are
unknown. A common read does not imply simultaneous server measurements.
Use `readObject(id)` for observed containment and lifetime only. A spawner
relationship requires separate evidence.

`readCompanion()` also reports level and firstHealth (value, revision,
order) for this visible lifetime. Regeneration may already have occurred.
For a verified owned device use `requestItemAttributes(id)` for raw
beast_loyalty_title, bm_single_max_training_points, bm_points_spent and
bm_points_available when supplied. Missing values may be omitted by
the server. Keep the device sample separate from the called creature.

### Passive owner, creature and ship events

Use the original authorized ordinaryActions receiver from scene entry.

* `readGrants()` returns CREO1 skills and CREO4 command grant counts with
  separate revisions. Include the same b_mode dependencies as ordinaryAbility.
  `onGrants({actor,order,before,after})` observes changes per received package.
  Missing or invalid command state gives null. commandCount counts distinct
  names. The map gives individual grant counts. readCharacter().points is
  calculated. No independent unspent balance or native write count is supplied.
* Set `creatureTemplates` to exact authorized shared mobile or creature paths
  and provide the matching template resolver for CRCs. `onCreature` supplies
  id, lifetime, order and current. `readCreature(id,lifetime)` returns the
  visible target and available CREO fields with observation orders. Null
  indicates loss of visibility or session. A shared appearance cannot prove
  encounter registration, NPC identity, cause of loss or continuation.
* `onGameEvent` reports projectile, shipHit and shipDamage independently.
  The projectile's shortShipId is a reusable short identifier. scaledDirection
  encodes direction only. The damage attacker may be zero and its position
  may then be the victim's. No volley linkage, shooter, gun selection, speed,
  seat ownership or damage attribution is inferred. These observations do
  not fire weapons or accept boarding.

### Category and item observations

`readGcwCategory(category)` reads the exact current GILD field 2 key,
score object ID, revision and imperialPercent including zero. Missing,
ambiguous or invalid data returns null. Field 3 remains available through
`readGcwShare(group)`. Neither percentage is a regional population count.

To explicitly remove a decorative item's trade restriction, supply an
unchanged current().session and itemInfo with tangible and decorative
both true from matching item data. Use objectMenu on the exact owned
inventory item. After inspecting the fresh enabled notified root 157
`@ui_radial:no_trade_removable`, authorize and call
`removeNoTrade(item,sequence,entry.item,offer.target.lifetime)` once.
This submits a potentially irreversible selection. Verify the resulting
system message, current attributes and restrictions independently. Never
treat disappearance of the root or submission alone as success.

Include `disposable/swg_test_studio/combat_event.mjs` with ordinary_pages.
The existing onGameEvent callback also receives the following observations.

* `pvp` reports received faction, status and both attackability flags for
  the owner or a configured visible peer. Compare each recipient's own
  observations independently. Expiry, targeting and actual impacts are
  separate.
* `objectEffect` carries subject, current visible object lifetime where
  known, label, effect and hardpoint or transform. `stopObjectEffect`
  reports the label and softTerminate flag. Labels can repeat. Neither
  message measures rendered duration or proves removal.
* `openedContainer` preserves the received sequence, container ID, slot and
  visible direct children when the container is known. The server packet
  has no corpse flag or completeness marker. Keep showLootBox rows, source
  identity and subsequent inventory updates separate. Compare exact item
  IDs and lifetimes where available.

### Missile and destruction messages

The ordinary `onGameEvent` receiver keeps these incoming observations
separate, with receipt order and visible object lifetimes where available.

* `missileCreated` supplies missileId, source and target IDs and positions,
  integer impactTime, missileType, weaponIndex and targetComponent.
  The weapon index is a slot. Neither an inventory item ID nor the
  acquisition target is established. A target ID of zero can occur.
* `missileUpdate` carries its own missileId, ship, countermeasureType,
  updateType and known outcome. The ship can be zero. A failed
  countermeasure is not a final impact.
* `shipCollisionUpdate` supplies a transform, velocity and syncStamp.
  This correction provides no pre-impact speed, terrain cause, mass or
  measured hull loss. Observe shipDamage separately.
* `shipDestruction` and `shipComponentDestruction` preserve explicit
  server notifications with severity and, for components, chassisSlot.
  `sceneRemoval` reports a known visible object's prior lifetime and
  hyperspace flag. It cannot establish destruction or identify a killer.

The persisted weapon.original_max_range object variable has no independent
ordinary readback here. Keep it unknown even when a displayed or effective
range is available.

### Owner defense samples

Pass `onDefenseSample(sample)` to ordinaryActions before the scene. For
the selected owner, each observed CREO4 modifier revision and CREO6 buff
revision supplies source, order, current buff rows and the latest observed
modifier values, modifierRevision and modifierOrder. A missing sample is
null. Compare the two orders to identify an older modifier sample. Multiple
writes can arrive together. The observations cannot establish a server
cache refresh, the reason a buff disappeared or the value used on a hit.

Successful combat spam preserves `damage.blockingArmor` as the wire object
ID (including zero). Neither this ID nor blockedDamage measures armor
absorption. rawDamage is the game's reported field. It cannot reconstruct
the individual stages of bonuses, mitigation, armor or the original roll.

For selected world markers, supply `tangibleTemplates` with exact shared
tangible paths and the matching CRC resolver. `onGameEvent` emits
`tangibleCreated` with subject ID, lifetime, template and observed pose.
Compare `sceneRemoval` by subject and lifetime. The ground missile marker
uses `object/tangible/space/content_infrastructure/shared_ground_missile_marker.iff`.
The missile message carries no marker ID. Keep the marker, missile and
victim observations separate even if their locations match.

### Additional owned items and scene state

Supply `noTradeTable` as the matching decoded no_trade_removable.tab
text to ordinaryActions. For a nondecorative inventory item provide
`itemInfo.tangible` and first await `requestItemAttributes(id)` for the
actual static name. For template-keyed items without a static name,
itemInfo must supply the exact serverTemplate and sharedTemplate from
matching game data. Verify that mapping independently for the selected
instance. An intangible device must be directly held in the observed
owner datapad. Resolve template CRCs with matching assets.

`noTradeEligibility(id,lifetime)` checks the current item and returns
the matched key, legacyOnly flag and containment for table matches.
Unverified items are rejected. A legacy entry can lack a current restriction.
Use the same separately authorized `removeNoTrade` only on the current
enabled, notified root. Neither eligibility nor a message proves tradeability
of a containing object or acceptance by a seller. Check item attributes,
menu changes, and any actual transaction result independently.

`onGameEvent` emits `lifeDaySnow` with the received 0 or 1 value, order,
surface and scene for a matching supported ground scene. This is a
scene-state notification. It does not establish visible weather.

For DNA collection, `readGrants()` and `readTargets()` can report owner
command counts and currently observed target lifetimes. The game uses
look-at before intended target. The command requires native toolbar input.
The protocol-only client does not submit it.

### Ordinary combat observers, private containers and GCW commands

On one ordinaryActions receiver, call
`watchImpactPair(attacker, attackerLifetime, target, targetLifetime)`
with two visible IDs and their current readObject lifetimes. This adds
only that directed pair's CM204 rows to the existing owner onImpact
stream. Pass null to clear. Rows carry order, weapon, actionId and
actionNameCrc. Delivery cannot confirm animation playback.

For a verified private container, itemInfo must independently report
`{container:true, privateContainer:true, lockOwner, lifetime}` for its
current instance. Use a fresh objectMenu reply and call
`lockAddPlayer(id, sequence, entry.item, lifetime)`, `lockRemovePlayer`
or `lockAccessors` with the same arguments. The owner path checks
the current Lock parent and enabled, notified stock child. Keep one
lock interaction outstanding. On a new matching prompt, read
`readLockPage()`. For add/remove, `submitLockName(page, order, firstName)`
requires separate authorization. Only supply an independently selected
first name. The server resolves the player. Request a fresh accessor
view for independent evidence. Its rows retain full names and guild
labels as supplied. This player-associated page lacks a container ID
and the server can truncate the list. Neither a notice nor absence
from a page proves settled permissions.

A visitor can submit `openPrivateContainer(id, lifetime)`. Compare
the returned sequence with onGameEvent openedContainer, container
and lifetime. Personal containerError events carry the received key
and target separately. container08 and container08_prose mean no
permission. These errors have no action sequence and a missing target
cannot identify the container. Silence leaves the result unknown.

`gcwscore()` and `gcwSkirmishCityHelp()` each require host approval
and return the matching owner queue reply. Observe onPrompt,
onGameEvent and readStatus() separately for any delivered page,
message or performance change. No command confirms continuous playback.

### Observed creature weapons and conversation lines

For allowlisted creatureTemplates, onCreature and readCreature expose
`fields.weapon` only after a CREO6 field 12 observation. Its value is a
decimal ID string including explicit "0", with the original receive order.
`weaponObject` holds the visible object's ID, lifetime and template
(path or supplied CRC) when available. Missing visibility gives null.
Reuse of a removed ID requires fresh equipment evidence. CM204 animation
messages never set this field.

With a stable current().session, onObservation kind `npcDialogue` retains
the speaker id, lifetime, receiver-local sessionId, startOrder, source and
order. sessionId is an opaque local label. Each entry in lines has the
original plain text, zero-based choice or null, and ordered binary parts.
Type 5 preserves table, numeric index and key. Type 6 preserves text.
Type 1 also continues through npcProse. npcStop retains the separate
final string ID, prose and response. Keep each revision, including empty
choice lists. These observations do not create interaction tokens or
send replies. The current stock conversation window supplies its own
response token and localized labels.

After reading a current lockAccessors list, call
`acknowledgeLockAccessors(offer, row)` with that readLockPage result
and an explicit zero-based row. Studio requests separate authorization
for the matching OK response. Submission retires that page and allows
a fresh menu request. A real inbound close also retires the interaction.
Neither event establishes a change to any permission.

### Additional ordinary receiver observations

* Set `sceneTemplates` to exact shared .iff paths under object/weapon/
  or object/ship/. Supply matching assets.template for CRC resolution.
  onGameEvent kind `sceneObject` reports subject (full decimal ID),
  lifetime, template, order and state. Creation, receiver visibility
  after baselines, hidden state and loss are separate events. Visibility
  means observable by readObject. It says nothing about rendering,
  acquisition, ship short IDs, role or kill credit.
* onObservation kind `gcwRank` carries ordered before and after PLAY6
  snapshots independently of PLAY3. readPlayer().rank exposes the same
  data. Null means unavailable. An explicit rank of zero is preserved.
  observedRevision counts decoded PLAY6 updates locally, including the
  baseline. No wire revision or evidence of calculation is implied.
* For a credit-only NPC purchase, use requestTokenQuote followed by
  requestTokenMenu and confirmTokenPurchase with tokens set to [],
  positive integer credits and independently verified original localized
  prefix and creditSuffix. Retain punctuation and whitespace. The host
  must validate both fragments during authorization. Ambiguous prices
  with additional digits are rejected. A submitted Buy spends the quote.
  Observe wallet changes, shortage messages and item delivery separately.

### Ordinary reward, bait and performance selections

* After objectMenu, use `chooseReward(item, sequence, entry.item, lifetime, key)`.
  Supply the item's current readObject lifetime and an independent
  itemInfo.rewardChoices mapping from stock root number to static item
  key, with itemInfo.lifetime set to that lifetime. Studio checks the
  current owner inventory and exact enabled, notified root label.
  Observe grants, inventory and container loss separately.
* Set current().fishingIdle only from independent current evidence.
  Provide the actual hold_r arrangement, resolved pole and bait templates,
  replicated positive bait count, and itemInfo for the attached bait with
  lifetime, serverTemplate and independently observed baitCondition
  (2 worn or 3 shredded). Use `requestBaitMenu(pole, bait, condition)`
  and separately authorize
  `discardSyntheticBait(pole, sequence, entry.item, bait, condition)`.
  The child selection is single-use. Missing wear or idle evidence blocks
  selection. Never derive wear from the offered label. Inspect consumption
  and exhaustion separately. Studio does not cast or replace bait.
* Pass decoded matching performance.tab text as performanceTable.
  `bandDanceFlourish(index, dance)` checks the numeric owner grant and
  unique stock dance row. Authorize the exact bandFlourish parameters.
  Its queue reply is independent of onGameEvent animationAction (CM242)
  for the owner or a visible selected peer. The latter preserves action,
  subject, observed lifetime and order. An unobserved owner lifetime is
  null. CM358 musicFlourish remains separate. Neither confirms playback.
* Successful requestItemAttributes returns restrictions alongside the
  original sample. Display labels and Bio-Link pending, unknown or named
  values come from that item revision. Null means unavailable. No label
  proves the exact noTrade variable, no-drop test, attached script or
  linked object ID. A missing label cannot establish an unlinked item.

### Owner display setting, addressed chat and outgoing NPC responses

* `readPlayer()?.showBackpack` reports the replicated owner setting.
  `onObservation` kind `showBackpack` carries order, before and after.
  Null or missing means unavailable. False is an explicit setting.
  Equipment, toggling and actual rendering are independent.
* `onGameEvent` kind `addressedSpatial` requires the ordinary actor as
  both controller recipient and spatial target. It carries subject,
  visible lifetime when known, recipient, target, order, numeric chatType
  and ordered messages with original table, index, key and position.
  Free text and source names are excluded. Resolve numeric types using
  the matching spatial_chat_types TYPS order, starting at one. In the
  checked stock data scream is 79 and stutter is 86. These events do
  not establish a payment or any other action.
* Use `load(library,{ordinaryWorld:true})` with the matching
  `worldActions` Peer on that World and a stable current().session.
  The tester continues to use the stock window and respond action.
  `onObservation` kind `npcResponseSent` reports the original token,
  choice index, sequence, speaker id, lifetime, stockLifetime, sessionId,
  startOrder, choiceOrder and selected line after local sender acceptance.
  The line preserves any supplied @table:key text or packed references
  in parts. No response is generated by the observer. A displayed list,
  final line or rejected action produces no sent-choice evidence.
  Transport submission does not confirm delivery, acceptance or award.
