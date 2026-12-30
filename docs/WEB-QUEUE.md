# Preview one round of work

Use the Studio subcommand below with an anonymous snapshot from the coordinator.
Pin the build digest and fresh run nonce independently before the run.

```sh
python3 swg-tests.py web-fleet queue snapshot.json --expected-sha "$WASM_SHA256" --expected-run "$RUN_NONCE"
```

The following synthetic example proposes case 12 on surface 1. Case 11 is
blocked. Case 21 already owns surface 2, so case 31 stays queued.

```json
{
  "schema": "swg-queue-v1",
  "run": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "roles": [
    {"role":"seat-a","surface":1,"eligible":true,"active":null,"ready":[12,13,14],"blocked":[11],"finished":[10]},
    {"role":"seat-b","surface":2,"eligible":true,"active":21,"ready":[22],"blocked":[],"finished":[]},
    {"role":"seat-c","surface":2,"eligible":true,"active":null,"ready":[31],"blocked":[],"finished":[]}
  ]
}
```

- Give each role a fixed input surface. Use the same number across all seats
  sharing one input context, even across hosts. Only independently addressable
  contexts get different numbers. A visible HUD alone never establishes eligibility.
- Keep every single-use case ID in exactly one state on one role for the run.
  List independent, unstarted work in priority order under `ready`. Move a hold
  from `blocked` to `ready` only after its dependency clears. A started case
  stays `active` until retired to `finished`, including failures and timeouts.
  An active case holds its surface even if its role becomes ineligible.
- The preview picks the first ready case on each free surface. If roles compete,
  it prefers fewer retired cases, then a deeper buffer, then role name.
  `refill` gives the number of additional independent cases each eligible
  role needs to cover its current or next assignment plus two follow-ups.
- State counts describe the input. `assigned` counts occupied surfaces,
  `parked` counts ready cases on ineligible roles and `ready` counts all other
  queued cases that cleared dependencies. `idle_after_proposals` projects
  how many surfaces would remain unassigned. A valid preview exits zero,
  including when no work can start.

This command only reads a snapshot. The sole coordinator must compare
`snapshot_sha256` to the current bytes under its lock and move each accepted
case from ready to active before issuing input. Recompute on any change.
Repeated reads of the same snapshot produce the same proposals. The reader
cannot detect omitted history or arbitrate competing coordinators. Measure
actual gameplay and outcomes separately with `web-fleet activity`.

Supply a local JSON file up to 512 KiB with the exact fields shown. Use
lowercase hexadecimal for the run (32 digits) and build (64 digits), 1–128
unique anonymous role names matching `[a-z0-9][a-z0-9_-]{0,31}`, surface
numbers 1–128, and at most 4,096 unique case IDs from 1 to 2,147,483,647.

## Give each eligible actor a first input

Use `swg-queue-v2` if a case can finish without receiving input. Add
`first_input_case` to **every** role. Start with `null`. When retiring the
first case with a confirmed test input, record its ID from that role's
`finished` list and keep it for this run. A failed assertion after input
counts for rotation. A login, passive HUD read or pre-input timeout does
not. Park an unsafe role until it is eligible again. Leave dependent steps
blocked and retire any started case before handing off its surface.

For example, on one free surface, a role with two pre-input timeouts and
`first_input_case: null` goes before a role with one confirmed input.
Within each group Studio still prefers fewer retired cases, deeper buffers
and then role name. Other surfaces can keep working independently. The
coordinator must verify the actual input receipts. A preview can check
the ID against the role's history but cannot verify delivery or award credit.
The command and report format are unchanged for both snapshot versions.
