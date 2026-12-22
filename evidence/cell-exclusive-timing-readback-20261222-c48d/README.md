# Historical partial-release exclusive timing readback

This directory records a Python reanalysis of the existing normalized summary
`evidence/cell-loader-cache-20261218-3cf44/normal-observer-summary.json`.
It is not a new native observer run, a Rust performance test, a WAN experiment,
a full model evaluation, or a blockchain throughput qualification.

The interpreter is `scripts/read_cell_partial_release_timing_v1.py` and its
controls are `scripts/test_read_cell_partial_release_timing_v1.py`. The reader
requires the exact historical observer source at
`trillionnium/crates/trnm-data-availability/examples/partial_release_observer.rs`.
That source is unchanged between the initially reviewed `c665401745ec19099320f9181a305e8576b76edf`
and this checkout's `d077af73296b4e61f07aff93afbcd64073fa36ed`.

## Interpretation

The Rust observer starts its phase clock before acquisition. Its
`complete_readback_ns` uses that same clock and therefore includes acquisition.
The typed computation starts a separate clock; `admission_and_compute_ns`
includes `admission_ns`. Summing all four original values double counts work.
For a successful phase this reader derives:

- Acquisition: `acquisition_ns`.
- Complete readback after acquisition: `complete_readback_ns - acquisition_ns`.
- Typed admission: `admission_ns`.
- Typed compute after admission: `admission_and_compute_ns - admission_ns`.
- Other observed work: `wall_ns - complete_readback_ns - admission_and_compute_ns`.

All derived intervals must be nonnegative and sum to the observed wall interval.
Wall seconds convert to integer nanoseconds using the exact Decimal coefficient,
not context-rounded multiplication. The reader preserves the fixed six-case,
twelve-phase roster, the original shared 120-second case deadline and actual
protocol counters. A successful warm phase must satisfy the pinned observer's
zero connection/received-byte/sent-byte assertions. Failed warm phases retain
nonzero counters and their elapsed time. This is a check of this observer's
contract, not a universal zero-network rule for cache eviction or repair.

The result uses logical, fully verified release bytes divided by the entire
synthetic phase time, including admission and computation. Protocol counters
are not total TCP/IP or physical disk bytes. The input is a normalized summary,
whose native origin cannot be authenticated by this reader. Setup failures
recorded as `not_completed` without a measured phase wall interval are outside
this reader's input profile and are explicitly refused. No synthetic timings or
successful denominators are invented for them; retain the original failure
record separately when auditing such a run.

## Results and controls

`readback.json` retains six cases and twelve phases. It keeps `qualification`
false. In the final 16 MiB warm phase, the original 68.218408418 seconds split
into 17.837549633 seconds acquisition, 11.791678336 seconds subsequent complete
readback, 9.765955028 seconds admission, 28.821821580 seconds computation after
admission, and 0.001403841 seconds other observer work. Zero added network did
not make this warm observation faster than its preceding 48.001017336-second
cold observation.

The tests cover the real historical fixture, timer semantics, duplicate or
missing cases/phases, fixed workload identity, shared original deadlines,
verified byte/member counts, unsupported source identity, invented rates,
nonfinite and boolean numbers, duplicate JSON keys, failed phases, actual warm
network assertions, and exact nanosecond conversion. Execution results, source
digests, commands and exit codes are recorded in `validation.json`; raw stdout
and stderr remain beside it. No native process has been rerun for this receipt.

The initial deep-JSON control used 2000 nested arrays, which this Python runtime
accepted before the reader correctly rejected the top-level array as the wrong
schema. That control expected the wrong refusal path and failed. Its logs and
receipt remain as `initial-depth2000-*`. The corrected control uses a nested
object with 10000 arrays, reproducing the independently observed parser
`RecursionError`; the reader converts that exception to its structured refusal.

## Reproduction

From the repository root:

```sh
python3 -m unittest discover -s scripts -p test_read_cell_partial_release_timing_v1.py -v
python3 scripts/read_cell_partial_release_timing_v1.py --summary evidence/cell-loader-cache-20261218-3cf44/normal-observer-summary.json --observer-source trillionnium/crates/trnm-data-availability/examples/partial_release_observer.rs
```

If the checkout is sparse, materialize the named historical evidence directory
before running the tests. Preserve the original fixture and observer unchanged.
This receipt closes a narrow evidence-interpretation gap; it does not close the
project's independent-domain retention, real-model quality, runtime adoption,
or confirmed transaction throughput gates.
