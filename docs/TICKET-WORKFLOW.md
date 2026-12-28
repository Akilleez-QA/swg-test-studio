# Jira ownership and release checks

**Claim before implementation. Test in the game before committing. Verify the push and evidence comment before marking Done.** One coordinator owns each ticket. Other workers can run disjoint tests under that coordinator.

Studio keeps a local record of checks performed through the Atlassian connector, the game and Git. The operator performs those actions. The ledger validates the sequence, identity, revision and supplied evidence. It has no network client, cannot authenticate the evidence independently and cannot stop someone working outside Studio. Keep the source receipts in a private location for audit.
This ledger does not claim a [named worker assignment](../PULL.md) or change any shared queue state. Keep the coordinator’s workspace outside the shared board directory. Only the assigned tester can carry out that tester’s approved procedure.


## Start a ticket

1. Use the Atlassian connector to confirm the operator's account ID. Read the current issue, acceptance criteria, recent comments and coordination board. Select a **To Do** implementation ticket that the team is ready to start. Exclude epics, Investigation work, explicit holds and conflicting activity. A legacy To Do assignee alone does not establish an active claim.
2. Check each approved remote branch for an existing implementation by key and behavior. Record the selection on the coordination board. Have all local workers share one coordinator workspace. Give each attempt a unique, stable worker ID.
3. Record a `reserve` receipt. Only the winner may proceed. Recheck the live issue before each change. Stop on another worker's claim, a change of scope or an unexpected assignment.
4. Assign the ticket to the authenticated operator. When assignment succeeds separately, verify and record `assigned`. Move it to **In Progress**. A single transition that also sets the assignee can go straight to `claimed`. Verify the issue ID, key, status and account ID through a fresh read. Record `claimed` before implementing or testing.

Check team holds before selection. Pass `--hold SWG-N` for each held key on every record or adoption command. The Python API accepts `TicketLedger(workspace, holds=...)`. Holds apply to that invocation. The ledger never fetches a team hold list.

## Commands

Use one local workspace for all tickets, even when tests run on remote machines. Read the inert examples in the first two commands. Each later write takes one reviewed JSON object. The example issue, identities, hashes and times are placeholders.

```sh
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

Account IDs stay in the operator's private input. The ledger records the operator's SHA-256 fingerprint and whether the assignee matches. Keep credentials, tokens, raw connector responses, screenshots and private messages out of this format.

## Release checks

Choose the approved repository and destination branch for the ticket. The template uses an illustrative branch and grants no publication rights. Use full lowercase Git object IDs and 64-character SHA-256 evidence digests. The examples use Git SHA-1 repositories.

| Receipt | Verify before recording |
| --- | --- |
| `reserve` or `adopt` | Supply `targets`, one entry per repository. Each has `repo` in owner/repo form, `branch`, inspected `remote_head` and `matching_commits`. Use an empty array only after checking for prior fixes. |
| `tested` | Complete implementation, build and regressions. Verify every acceptance criterion in the actual game. Retain the build, environment, procedure, outcomes and cleanup. Refresh the upstream scan and repeat the full target list with each exact tested Git `tree`. Include `game` with `implementation_complete` true, `kind` set to `in-game`, a positive `required` count, the same `passed` count, zero `failed` and the report's `evidence_sha256`. A rehearsal or a connected actor cannot establish this result. |
| `committed` | After the test gate, commit only the reviewed files with the issue key. Record one `target` per new commit. Include the tested target fields, `commit` and `parent`. The tree must match. Both parent and fresh remote head must match the tested base. Recheck ownership and the remote before publishing. |
| `pushed` | After all commits are accounted for, push each pending commit without force. Verify the actual branch and record `target` with `repo`, `branch`, `commit` and `remote_head`. If another push advanced the tip, fetch it, verify ancestry with `git merge-base --is-ancestor COMMIT HEAD` against the fetched tip and supply `ancestry_sha256` for that successful check. |
| `commented` | Add the Jira comment with links to verified commits and the in-game results. Read it back. Supply `comment_id` as a string, the verified `commits` map using lowercase owner/repo keys and full SHAs, and the same test `evidence_sha256`. |
| `done` | Move the ticket to **Done** promptly through the connector, then verify the final status, assignee and same `comment_id`. |

A matching commit alone stops selection for review. If exactly one existing change satisfies the requested implementation, supply `matching_commits` containing its SHA and an `equivalent` object with that `commit`, its `tree`, `complete` true and the comparison's `evidence_sha256`. Repeat this proof when submitting `tested`. After the actual game checks pass on that exact tree, Studio retains the existing SHA. Skip making a duplicate commit. Read the remote and record `pushed` for the verified existing change. Partial, ambiguous or unrelated matches need review.

## Recovery

- **Interrupted or rejected step.** Check `show`, Jira and Git before retrying. A rejected receipt leaves the last verified state intact. If the external change already succeeded, read it back and submit the missing receipt. Retry only a confirmed missing action. Keep unresolved work open and record the blocker in the coordination log.
- **An earlier claim outside Studio.** Use `ticket-workflow adopt --file FILE` only with the original coordinator's verified ownership record. Start at revision 0 and supply fresh In Progress evidence, the same worker and the branch checks. Include `prior` with the matching `worker`, `key`, `issue_id`, operator `account_id`, `from` set to To Do, `to` set to In Progress, `verified` and `authorized` both true, original confirmation time `claimed_ms` and the original claim receipt's `evidence_sha256`. A cached list cannot establish a claim. Adoption cannot replace an existing reservation.
- **Branch moved before a push.** Inspect the changes and rerun the game checks on the new candidate. Use `retested` with the same fields as `tested`. The ledger preserves unchanged commits. For already published targets, include their tested tree, current remote head and the single published SHA in `matching_commits`, with ancestry evidence when needed. Only the outstanding targets need publication.
- **Jira unavailable after a push.** Preserve the verified SHAs. When access returns, recheck ownership and the existing comments and resume with the missing checkpoint. Never commit or push a second time to repair a Jira failure.

The append-only SQLite history lives in `ticket-workflow/ledger.sqlite3` under the chosen workspace. Local reservations have no time-based takeover. Keep the coordinator directory private and back it up with its evidence. Separate workspaces do not coordinate each other. Across machines, route claims through one coordinator and consult live Jira and the shared board.
