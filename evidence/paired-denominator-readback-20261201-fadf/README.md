# Paired evaluation denominator validation

Base source: `ffc45b158ddca823c812ee214f751cdd09fecd0f` (Chain #1052).
The existing [Hepta paired runner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/04d0581ca6e8e0730824f6e4d43e7fc489784889/scripts/cell_experiments/paired_cold.py)
checks task identities and model input token identities across both the future
and retention panels. The Chain archived-score reader checked per-row hashes,
paired effective inputs and totals, but omitted these two uniqueness checks.

## Original counterexample

The existing public authored fixture has one future pair and a success-count
delta of one. Copy its future task and both original model rows, then recompute
the request, row, cold-receipt and result statements. The original Chain reader
accepts three total paired rows and a future delta of two. Renaming the copied
task and record also passes. No new inference or training is performed.

`MUTATED_*.json` retain that altered request, admission, result and the original
reader's returned score. These deliberately modified statements are neither
original native receipts nor newly signed transactions. The regression tests
construct the altered rows from the same original public fixture and retain
the exact before/after refusal boundary.

## Change and observed validation

The reader keeps one task-identity set and one token-input-digest set across
both panels. A duplicate causes a refusal before a score is returned. The
existing output schema, acceptance amounts, signatures, source identities,
owned-cost collector and authority fields retain their meanings.

- Original evaluation suite: 17 methods passed (`BASELINE.txt`).
- Four new adversarial methods against the original reader: all four failed
  their expected-refusal assertions (`COUNTEREXAMPLES_BEFORE.txt`).
- Final evaluation, loop identity, intake, payment binding and semantic receipt
  suites: 55 methods passed (`REGRESSION_AFTER.txt`).
- Original repository preflight and `git diff --check` passed.

Run the focused controls from the repository root:

```sh
PYTHONPATH=scripts python3 -m unittest -v test_dev_circuit_evaluation.PairedDenominatorTests
```

Run the retained related suites:

```sh
PYTHONPATH=scripts python3 -m unittest -v test_dev_loop_identity test_dev_intake_evaluation test_dev_circuit_evaluation test_dev_evaluation_payment test_dev_semantic_receipts
```

The check establishes consistency of declared task and input identities. It
does not authenticate tokenizer execution, an independent user's held-out
task, a signature, a learning gain or a payment. A coordinated forgery of all
untrusted statements remains outside this read-only reader's authority.
Fresh CI and the exact-source native funded lane remain necessary before
integration; the older native results are not transferred to these source bytes.
See `OBSERVATIONS.json` for file identities and the actual observation scope.
