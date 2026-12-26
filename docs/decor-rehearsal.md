# Rehearse a room on a dedicated Studio fixture

Use the [room designer](decorating.md) for layout work. This fork also tests
whether a dedicated WhiteNGold fixture can create a reviewed set of props at
the intended positions and remove them again. The rehearsal runs from Studio.
It adds no controls to the player client.

## Prepare one room

1. Use an isolated test server with the matching fixture classes, including
   the [scenario family](fixture-scenario.md). The rehearsal needs both
   `scenarioBaseline` and `scenarioPose`. Run
   `python -m swg_test_studio.agent_fixture refresh --check` in this checkout
   to check the dispatch files. Check the deployed class versions separately.
2. Bind a dedicated role in the Studio environment. Its character must own and
   administer the test building, have god mode off and stand in the exact
   target cell. Keep it still. No other players can be present in the building.
   Empty the target room of everything except the owner. Keep the entire
   fixture exclusive until restoration is verified. Stop any recording and
   use a fresh scenario name.
3. Prepare a small local catalog containing only individually reviewed,
   inert server templates. Use the matching rigid bounds and measurement
   profile. Review creation scripts and special item behavior on the server
   before approving a template. An empty flags column alone proves nothing
   about a script. Keep your environment, catalogs and receipts private.
4. Create a new room for the test cell in local metres. Use **Add design…**
   to copy a free assembly into it. Check the local floor height, object
   pivots and heading in **Height view**. Select **Review** and resolve every
   note and error. Export this single room.

Rehearsal accepts 1 to 100 new pieces. Each needs a unique match in the
approved catalog with the same model, profile and exact measured bounds.
Surveyed rooms, originals, fixed objects, editor copies, flagged objects,
named variants, blockouts and estimated bounds are excluded. The designer can
still display them. The building contents report must fit within 200 rows,
including the new pieces. The rehearsal creates supports before their children.

## Inspect the request

**Rehearsal…** opens the operator dialog. Fill in the role, building object
ID, cell name, scenario, catalog, bounds and profile. **Review design** reads
the plan and files locally. Adding a fixture environment binds the review to
the selected configuration. Editing an input invalidates the preview.

The same review is available from the command line. Replace the illustrative
IDs, role and file names below. Without an environment this command only
checks the plan and produces an unbound request.

```sh
python swg-tests.py --workspace ./studio-lab decorate rehearse ./room.json \
  --building 61111111 --cell LivingRoom_1 --role builder --scenario room_01 \
  --catalog ./approved.tsv --bounds ./bounds.tsv --profile 35
```

For a bound **review**, add `--environment ./fixture.json` to that command.
Confirm `scope` is `review-only` and `bound` is true. Inspect the target,
ordered keys, template paths and X, Y, Z, yaw values in `request.placements`.
The full `review_sha256` covers the room, literal request, key order, profile
and environment. It is a change detector. An operator must still review the
catalog and control access to the isolated server.

## Run and read the result

Running the rehearsal **creates and removes objects on the test server**.
On Linux or WSL use **Run and restore…**, choose a new receipt path and
confirm the bound request. For the CLI, repeat the bound review command with
both `--apply REVIEW_SHA256` and `--receipt ./run-01.jsonl`. Substitute the
full digest from the bound review. Studio acquires the workspace lock, reads
the inputs again, checks the digest and reserves the new receipt before
contacting the fixture.

Studio checks the owner, building, room, occupancy and scenario state. It
opens a fresh scenario and verifies every placement both immediately and
after the last creation. It compares the template and cell, checks total
position error within 1 mm and checks yaw within 0.01° modulo a revolution.
When scenario membership is confirmed it requests removal and compares
the original direct contents, owner inspection and fixture state again.

| Receipt or result | Operator action |
| --- | --- |
| `event=result`, `ok=true`, `restored=true` | Confirm `checked` equals `requested`, `pose_verified` is true and cleanup is verified. Retain the receipt with the reviewed room. |
| Placement failed, restoration verified | Check `stage`, `status` and `cleanup`. Correct the design or environment. Review a fresh scenario before another run. |
| Only `started`, an interruption or unverified restoration | Keep the fixture isolated. Inspect its owner, scenario, tagged objects and contents against the baseline before further runs. A refused preflight can also leave restoration unverified. |

An unacknowledged creation or foreign scenario member can make automatic
teardown unsafe. Studio refuses to adopt unknown objects or resume an open
scenario. Avoid a blind cleanup or retry. A successful rehearsal confirms
the measured test poses and restoration checks only. Inspect visible mesh
contact, lighting, navigation and any long-term persistence separately.
