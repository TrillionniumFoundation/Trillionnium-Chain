# Local recovery across the checkpoint export interval

[Protocol](public_generation_protocol.md) · [Adapter](public_generation.py) · [Process audit](public_generation_run.py) · [Results](public_generation_results.json) · [Record checks](test_public_generation.py)

A fresh isolated consumer can resolve the pre-export interruption when the application only recognizes complete published generations. A process exit between an in-place native commit and checkpoint export still left the original consumer uncertain in both directions. Changing this boundary requires agreement by every reader. Existing in-place decisions cannot be reinterpreted.

## Measured behavior

Two separate runs produced identical reports. At each position a fresh process read the model and the number of published steps. Each original request was then retried twice, with two more cold reads. The table gives the increment relative to the starting position. Both the forward and the inverse operation gave the same increments.

| Process exit | First read | Retry one | Retry two |
|---|---:|---|---|
| Before native compare | 0 | Applied | Duplicate |
| After native compare before export | 0 | Applied | Duplicate |
| After export inside staging | 0 | Applied | Duplicate |
| Before directory publication | 0 | Applied | Duplicate |
| After rename before parent sync | 1 | Duplicate | Duplicate |
| After successful application without reply | 1 | Duplicate | Duplicate |

The history advanced once in each of four paired writer races. The other process got a historical reply for the same proposal or a stale result for a different ID. Missing middle generation, missing snapshot, earlier snapshot and inconsistent journal all prevented readback. The first implementation copied bytes with default file permissions and the native library refused the copied lock. The current copy preserves the original modes. All 21 tests in the four named modules passed.

## Conditions and cost

The serializing lock covers checking the complete published sequence, copying the last generation, native comparison, readback and publication. Event and state objects are already durable in the test store before comparison. Under the stated honest local process assumptions, only a rename extends that sequence. A cold reader takes the same lock and synchronizes the directory before returning. Before rename the predecessor remains complete. After rename the successor is visible as one directory containing a native journal, lock, local head and exported snapshot. A retry reads the exact original event or compares under the same lock with the predecessor. There are no external side effects of staging in this test.

The three published generations occupy 168, 1,629 and 3,090 logical file bytes respectively. Each holds another full journal. A pre-export exit on step two leaves a further 3,090 bytes of staging. A post-export exit there leaves 3,174. These copies remain unselected. No reclaim policy was tested. Retaining every generation costs quadratic journal bytes under fixed record size. The adapter is limited to the two-step profile, a single cooperating lock and one filesystem. File lengths exclude filesystem blocks and directory overhead.

Directory visibility after a process exits is weaker than survival after power loss. No remote custodian independently records freshness. Restoring the entire local tree or losing a complete latest generation cannot be ruled out by these checks. There is no external eligibility, payment, model benefit, or consensus claim.

Use the unchanged Rust binary built by the [original procedure](public_step.md) and run from this directory in a new scratch location.

~~~sh
set -eu
work=$(mktemp -d)
python -B public_step_run.py "$PROBE" > "$work/control.json"
cmp public_step_results.json "$work/control.json"
python -B -m unittest test_public_generation test_public_step test_capacity_v3_owner test_capacity_v3_finite
for i in a b; do
  python -B public_generation_run.py "$PROBE" > "$work/$i.json"
  cmp public_generation_results.json "$work/$i.json"
done
~~~
