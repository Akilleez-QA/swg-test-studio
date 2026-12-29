# Same-generation health renewal

W1's authorized offer command can wait for a single W2 health observation when
the accepted service is at least 900 seconds stale. The default path requires a reviewed, retired C766
predecessor with no recorded action, events or pending driver. Run it before the normal health-dependent admission checks.
The caller must first authenticate W1 and restrict the request and action
using the installed launcher. The standing authority is limited to renewing
the existing zero-client health job.

For the original retired Entertainer predecessor in the C1443 launcher, insert
this inside the authorized offer branch before the first call to `current()`.
Keep the original idempotent path for existing offers and all other operations.

```python
if op == "offer" and not beta264.snapshot(*ctx)["fresh766"][k].get("phase1443"):
    from health1450.renew import ensure

    def validate(root, state, row):
        v.c.view(root, state)
        v.rewind(root, state)
        v.retired1443(root, state, row)

    def resume():
        current()
        print(tester, k, v.offer(ctx, k, *rest)["attempt"][:10])

    def notify(job, role, prefix):
        print("Awaiting zero-client health pass", job, role, prefix, flush=True)

    return ensure(ctx, k, rest[0], validate, resume, notify)
```

For a newly registered plan without a C766 row, use the explicit callback
`ensure(ctx, k, expected, None, resume, notify, first=first)`. The trusted
`first(root, state, case)` must authenticate the signed request, deployment
and eligibility for this original case and return its exact request SHA-256.
Every recheck requires that digest and an absent C766 row. The callback must
be read-only. Check tester availability again inside the normal offer after
collection, so W2 can finish the observation before taking other duties.

The validator must enforce the exact installed deployment and predecessor
without requiring health freshness. The resume callback always repeats normal
admission checks and uses the original atomic offer operation with the same
expected value. It must never substitute a different case or dispatch a client.

For a stale receipt W1 advances, readies and assigns the existing
`Controller-realm-health` job in one authenticated transaction through
`pull.process`. New immutable scope and procedure files commit to the previous
health report and current generation. The existing resource, dependency and
capability requirements still apply. Only W2 can claim and start that job,
perform the normal observation and finish with evidence through W2's own
managed pull session. A standalone health job does not use the refresh command.
The notification is local status output. Dispatch to the W2 worker remains a
host responsibility. No credentials or actor selection cross this boundary.

Concurrent callers can await the matching renewal. The manager does not hold
a writer lock while waiting. A verified W2 pass must survive normal pull
collection, receipt and generation checks before the unchanged offer can
resume. A timeout, missing worker, evidence change or partial result stops
the caller. Preserve outstanding work and use the existing queue to inspect
its status. The gate never withdraws or retries an offer.

## Offline verification

Run `python3 -IB check.py /path/to/compatible/studio-release`. The path supplies
the installed Python modules. Tests generate a new temporary synthetic board
and use real SQLite queue transactions. No live board, system credentials,
network, observer, client or service is used.
