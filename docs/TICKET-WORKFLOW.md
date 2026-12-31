# Jira ownership and release checks

**Assign the ticket and confirm In Progress before starting.** One coordinator owns each ticket. Other workers can run separate tests under that coordinator.

When the team publishes an **implementation** for review, commit and push the complete implementation, verify the remote revision, and link it in Jira with the actual test status. **Leave the ticket In Progress** during implementation publication so testers know it still requires verification. Record additional results against the same commits as testing continues.

During **testing**, distinguish implementation status from test status: close a ticket to **Done** only when **100% of acceptance criteria pass** with verified in-game evidence and readback confirmation. If any required check fails, is partial, or remains blocked, leave the ticket **In Progress** so the team knows it still needs work.

Teams that require a full game pass before publication can instead choose the tested workflow. Follow the policy approved for the repository. Both workflows require verified ownership, complete implementation, duplicate checks and a verified remote revision.

Studio keeps a local record of checks performed through the Atlassian connector, the game and Git. The operator performs those actions. The ledger validates the sequence, identity, revision and supplied evidence. It has no network client, cannot authenticate the evidence independently and cannot stop someone working outside Studio. Keep the source receipts in a private location for audit.
This ledger does not claim a [named worker assignment](../PULL.md) or change any shared queue state. Keep the coordinator’s workspace outside the shared board directory. Only the assigned tester can carry out that tester’s approved procedure.


## Start a ticket

1. Use the Atlassian connector to confirm the operator's account ID. Read the current issue, acceptance criteria, recent comments and coordination board. Select a **To Do** implementation ticket that the team is ready to start. Exclude epics, Investigation work, explicit holds and conflicting activity. A legacy To Do assignee alone does not establish an active claim.
2. Check each approved remote branch for an existing implementation by key and behavior. Record the selection on the coordination board. Have all local workers share one coordinator workspace. Give each attempt a unique, stable worker ID.
3. Record a `reserve` receipt. Only the winner may proceed. Recheck the live issue before each change. Stop on another worker's claim, a change of scope or an unexpected assignment.
4. Assign the ticket to the authenticated operator. When assignment succeeds separately, verify and record `assigned`. Move it to **In Progress**. A single transition that also sets the assignee can go straight to `claimed`. Verify the issue ID, key, status and account ID through a fresh read. Record `claimed` before implementing or testing.

Check team holds before selection. Pass `--hold SWG-N` for each held key on every record or adoption command. The Python API accepts `TicketLedger(workspace, holds=...)`. Holds apply to that invocation. The ledger never fetches a team hold list.

## Commands

Use one local workspace for all tickets, even when tests run on remote machines. The first command prints an inert review example. The second shows the original tested workflow. The third shows an adoption receipt. Each write takes one reviewed JSON object. The example issue, identities, hashes and times are placeholders.

```sh
python3 swg-tests.py ticket-workflow template --review
python3 swg-tests.py ticket-workflow template
python3 swg-tests.py ticket-workflow template --adopt
python3 swg-tests.py --workspace qa-state ticket-workflow record --file reserve.json
python3 swg-tests.py --workspace qa-state ticket-workflow list
python3 swg-tests.py --workspace qa-state ticket-workflow show SWG-99999
```

Use `record --file FILE` for each subsequent receipt. Start with revision 0. Use the returned `revision` for the next write. `show` includes the current state and all earlier checkpoints. `next` lists acceptable receipts. Check the individual targets for partial progress.

Each receipt has `event`, `revision`, `worker` and `jira`. The latter contains the following fields.

| Field | Required evidence |
| --- | --- |
| `source`, `read_ms` | Use `atlassian-connector` and the UTC epoch milliseconds of that live read. Use a new read for each step. Studio rejects future, repeated and older-than-five-minute reads. Refresh the read after a long test. |
| `key`, `issue_id` | The exact SWG key and stable numeric issue ID as strings. |
| `current_user_id`, `assignee_id` | The connector account ID and actual Jira assignee ID. Only reservation allows a different assignee or null. |
| `issue_type`, `summary`, `labels`, `status` | The current issue fields. Include the complete labels array. The `implementation` label is required. The exact Investigation label and a standalone Investigation word in the summary are excluded. A `from-investigation` label alone is allowed. |

Account IDs stay in the operator's private input. The ledger records a fingerprint of the operator's ID, whether the assignee matches and a separate fingerprint of the issue type and summary. Reconcile any change in scope before continuing. Review the description, comments and acceptance criteria directly at each decision. Keep credentials, tokens, raw connector responses, screenshots and private messages out of this format.

## Choose the publication policy

After `claimed`, use the team's approved receipt. It fixes the workflow for the remaining life of that reservation.

| First receipt after the claim | When to publish | After the push |
| --- | --- | --- |
| `implemented` (review) | Publish the complete, reviewed implementation. Game testing can continue separately. | Record the test status in Jira. Keep **In Progress**. Later results use `updated`. A new implementation uses `corrected`. |
| `tested` (original) | Publish only once every required in-game check passes. | Record the evidence in Jira. If the team authorizes closure, record a separate verified `done` readback. |

Both receipts require the full list of `targets` with a fresh duplicate check, branch head and exact Git `tree` for each repository. Supply `game` with `implementation_complete` set to true, `kind` set to `in-game`, positive integer `required`, nonnegative integer `passed` and `failed`, and the SHA-256 of the private report in `evidence_sha256`. Count each required check once. Record the build, environment, completed checks, observed results, cleanup and remaining gaps. An untested change needs a report of what remains and why. Record build and regression checks separately. A rehearsal, timeout or connected actor alone cannot establish a game pass.

The first game report fixes the number of required checks. Keep this count through branch rechecks, retests and later Jira updates. A recheck or retest can retain the **current** report only if all Git trees and results are unchanged. Every `updated` receipt requires a new report. The ledger rejects a previously superseded report digest anywhere in the ticket's history, including across restarts.

The **review** workflow requires an explicit `game.status` matching these counts. The **tested** workflow keeps its original format without a status field. It requires all checks to pass.

| `game.status` | In-game results |
| --- | --- |
| `untested` | Zero completed checks. Both counts are zero. |
| `partial` | Some checks passed, none failed and some remain. |
| `failed` | One or more checks failed. Report the failure and its effect. |
| `passed` | Every required check passed. |

Keep unfinished fixes, unresolved scope and explicit holds out of publication. If a failure shows the implementation is incomplete, resolve it before declaring the implementation complete.

## Release checks

Choose the approved repository and destination branch for the ticket. The template uses an illustrative branch and grants no publication rights. Use full lowercase Git object IDs and 64-character SHA-256 evidence digests. The examples use Git SHA-1 repositories.

| Receipt | Verify before recording |
| --- | --- |
| `reserve` or `adopt` | Supply `targets`, one entry per repository. Each has `repo` in owner/repo form, `branch`, inspected `remote_head` and `matching_commits`. Use an empty array only after checking for prior fixes. |
| `implemented` or `tested` | Supply the reviewed targets and game report described above. Recheck the ticket and approved branch. |
| `committed` | Commit only the reviewed files with the issue key. Record one `target` per new commit. Include the reviewed target fields, `commit` and `parent`. The tree must match. Both parent and fresh remote head must match the reviewed base. Recheck ownership and the remote before publishing. |
| `pushed` | After all commits are accounted for, push each pending commit without force. Verify the actual branch and record `target` with `repo`, `branch`, `commit` and `remote_head`. If another push advanced the tip, fetch it, verify ancestry with `git merge-base --is-ancestor COMMIT HEAD` against the fetched tip and supply `ancestry_sha256` for that successful check. |
| `commented` | Link each verified commit in Jira and state the game results and remaining work. Read back the comment, assignee and **In Progress** status. Supply `comment_id` as a string, the verified `commits` map using lowercase owner/repo keys and full SHAs, and the same `evidence_sha256`. For review, also supply `test_status` equal to `game.status`. |
| `updated` (review only) | When further game results arrive, add or edit a Jira comment and verify the readback. Repeat the `commented` fields with the same commits, a new evidence digest and the current test status. Include the new `game` report using the original required count. The ticket remains **In Progress**. |
| `done` (tested only) | For a separately authorized closure, verify the final **Done** status, assignee and original `comment_id` through the connector. Studio never performs the transition. |

A matching commit alone stops selection for review. If exactly one existing change satisfies the requested implementation, supply `matching_commits` containing its SHA and an `equivalent` object with that `commit`, its `tree`, `complete` true and the comparison's `evidence_sha256`. Repeat this proof when submitting `implemented` or `tested` for that exact tree. Studio retains the existing SHA. Skip making a duplicate commit. Read the remote and record `pushed` for the verified existing change. Partial, ambiguous or unrelated matches need review.

## Correct a published implementation

After a verified review `commented` or `updated` receipt, keep the same claim and ticket **In Progress**. For new test evidence on unchanged commits use `updated`. For a complete, reviewed correction to one repository, record `corrected` with the same fields as `implemented`.

1. Recheck ownership, scope and every approved branch. Include all targets, with a new reviewed `tree` for exactly one repository and the previous reviewed trees for the others. Reconcile `matching_commits` against each repository’s published SHAs, newest first. For a second fix supply `[C1]`. For a third supply `[C2, C1]`. Stop on missing or unexpected matches. Omit `equivalent`.
2. Verify that the last published commit on each target remains reachable. If `remote_head` differs from that SHA, verify `git merge-base --is-ancestor PRIOR HEAD` against the fetched tip and supply the successful check’s `ancestry_sha256`. Supply a fresh `game` report for the new trees with the original required count. Use `untested` if checks are pending.
3. Record `committed` and `pushed` only for the changed target. Repeat the same `matching_commits` in `committed` with the reviewed tip as parent and no ancestry field. If the branch moves before publication, use `rechecked` with the same history and a fresh reachability check. Preserve an unchanged local commit.
4. Record `commented` with the latest verified SHA for every target and the new report digest and status. Earlier publications, comments and test results remain available in `show`. If interrupted, resume at `next`.

## Recovery

- **Interrupted or rejected step.** Check `show`, Jira and Git before retrying. A rejected receipt leaves the last verified state intact. If the external change already succeeded, read it back and submit the missing receipt. Retry only a confirmed missing action. Keep unresolved work open and record the blocker in the coordination log.
- **An earlier claim outside Studio.** Use `ticket-workflow adopt --file FILE` only with the original coordinator's verified ownership record. Start at revision 0 and supply fresh In Progress evidence, the same worker and the branch checks. Include `prior` with the matching `worker`, `key`, `issue_id`, operator `account_id`, `from` set to To Do, `to` set to In Progress, `verified` and `authorized` both true, original confirmation time `claimed_ms` and the original claim receipt's `evidence_sha256`. A cached list cannot establish a claim. Adoption cannot replace an existing reservation.
- **Branch moved before a push.** Inspect the changes and verify the new candidate. On the review route, use `rechecked` with the fields of `implemented` and the current test status. Supply a new report digest if the tree or results change. On the tested route, rerun the full game checks and use `retested` with the fields of `tested`. The ledger preserves unchanged commits. For already published targets, include their reviewed tree, current remote head and all published SHAs in `matching_commits`, newest first, with ancestry evidence when needed. Only the outstanding targets need publication.
- **Jira unavailable after a push.** Preserve the verified SHAs. When access returns, recheck ownership and the existing comments and resume with the missing checkpoint. Never commit or push a second time to repair a Jira failure.

The append-only SQLite history lives in `ticket-workflow/ledger.sqlite3` under the chosen workspace. Local reservations have no time-based takeover. Keep the coordinator directory private and back it up with its evidence. Separate workspaces do not coordinate each other. Across machines, route claims through one coordinator and consult live Jira and the shared board.
