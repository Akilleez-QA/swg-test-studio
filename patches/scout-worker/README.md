# Manual Scout worker digest update

**The adapter on main is still unpatched.** This optional local patch changes
only the expected digest of the movement-aware Scout worker. It does not
authorize a run or change any existing assignment.

Start at the repository root with a clean checkout. The SHA-256 of
`disposable/fresh_scout.mjs` must be
`f27b350f2f9d777154840374365060c12849086bb9edda2ab797a7b84d0fc276`.
Stop if the digest differs, the check fails or the patch has already been
applied. The patch has no surrounding context, so review the single changed
line before using the local checkout.

```sh
shasum -a 256 disposable/fresh_scout.mjs
git apply --check --unidiff-zero patches/scout-worker/worker-digest.patch
git apply --unidiff-zero patches/scout-worker/worker-digest.patch
git diff --stat -- disposable/fresh826.py
PYTHONPATH=disposable:. python3 -B -m unittest discover -s disposable/tests -p 'test_fresh826.py'
```

To undo only this local update on the same checkout, run
`git apply --reverse --unidiff-zero patches/scout-worker/worker-digest.patch`.
