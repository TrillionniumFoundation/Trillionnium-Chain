# Paired execution validation before development fee publication

Base: `74f36e5b7cfbce13dd73e98f25dd37bef06d7a94`, the published head of
[PR #1064](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1064).

## Finding and change

`scripts/dev_circuit_evaluation.py::execute` previously emitted `COST.json` and
`DELIVERY.json` after checking worker success, model labels and row counts.
The existing `paired_performance` function checked individual task/model rows,
effective input identity, retained outcome receipts, aggregates, generation
limits and Circuit routing only when the separate archived reader ran.

The real development native caller in
`trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2/circuit_evaluation.rs`
requires successful Python `execute_service` before `record_costs`, `complete`
and `settle_dev_output`. Its separate retained `reobserve` tests call `verify`.
Consequently the former live Python path could publish malformed evaluation
outputs before these later checks. This is a completion-contract gap; the
native development fee is explicitly `NoGain`, not a learning reward.

The patch adds nine production lines. It refuses an existing COST or DELIVERY
before invoking the worker, preserving the original bytes. After worker exit it
checks the actual evaluated REQUEST and calls the existing `paired_performance`
validator before creating either file. Refused worker output remains available
for diagnosis. This does not make the two file writes an atomic filesystem
transaction, authenticate arbitrary model execution or prevent a trusted owner
from changing files after validation.

## Executed controls

The six added methods exercise the actual `execute` function and its original
validators. Policy, source inventory and worker/metering entry points are
explicit unittest fixtures. The worker copies the original retained Circuit or
plain paired records, applies the stated mutation, and returns synthetic
counters 10 and 20. No model or teacher is called, no training is performed, and
no native payment or physical CPU measurement is claimed.

| Control | Former source | Patched source |
| --- | --- | --- |
| Original Circuit and plain rows | Both publish | Both publish |
| False success aggregate, both families | Both publish | Both refuse before COST/DELIVERY |
| Evaluated REQUEST differs, both families | Both publish | Both refuse before COST/DELIVERY |
| Wrong prediction with recomputed row/END/RESULT hashes, both families | Both publish | Both refuse before COST/DELIVERY |
| Missing actual cold row, both families | Both publish | Both refuse before COST/DELIVERY |
| Existing COST or DELIVERY | Worker executes; later exclusive write errors | Refuses before worker; bytes preserved |

Complete logs remain losslessly gzip-compressed in this directory. Their
uncompressed bytes, including unittest trailing spaces, are unchanged:

- `before.txt.gz`: unchanged production source, six methods, eight assertion
  failures and two file-creation errors. The two positive paths succeed.
- `after-focused.txt.gz`: six methods pass.
- `after-related.txt.gz`: first broader run, 85 pass and one missing original
  sparse-checkout fixture error. No test or acceptance assertion was weakened.
- `after-related-complete.txt.gz`: exact original fixture restored by Git blob,
  all 86 Circuit/intake/payment/loop methods pass, zero failures or skips.
- `current-source-controls.txt.gz`: 18 unchanged current-source controls pass;
  `current-source-controls-final.txt.gz` repeats them on the final rebound checker.

The first attempt to redirect the baseline test log used a nonexistent output
directory; the shell refused before Python ran. The corrected invocation is the
retained `before.txt.gz` run. This setup error is not reported as a test execution.

Reproduce from `scripts` with:

```sh
python -B -m unittest test_dev_circuit_evaluation test_dev_intake_evaluation test_dev_evaluation_payment test_dev_loop_identity -v
```

From `scripts/ci`, run `python -B -m unittest test_pq_corpus_current_v2 -v`.
The source manifest retains exact hashes of the final changed files, original
capture JSONs, logs and the unchanged frozen PQ inputs. The 50 retained JSON
files belong to three original archives (17 Circuit, 20 plain paired and 13
historical); they are not 50 independent experiments or users. Each paired
archive has two parent rows and two candidate rows. The only current-source
correspondence change is the existing development-plan entry and its dependent
map/checker digests; frozen source identities and HOLD remain unchanged.

## Limits and remaining work

The new synchronous semantic validation runs outside the existing owned worker
CPU counter, recorded worker wall time and worker timeout. Full-pipeline cost
and its end-to-end deadline remain unqualified; this patch neither charges that
additional cost nor claims training acceleration. Only the existing
`json_artifact/1` verifier is independently regraded; other supported receipt
types retain the original `answers_regraded=false` scope.

No Rust file, dependency, lockfile, schema, signed domain, monetary limit,
consensus profile or production flag changes. No Rust compilation, native
ledger replay or hosted CI was run in this local sparse checkout. Native
qualification requires actual execution at the published source. The broader
cross-user learning, model-family unification, Cold/Adopt/FinalUse, independent
utility evaluation and useful-work reward gates remain open.
