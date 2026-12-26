# Native observation cost on a fixed PoN development branch

Allowing three extra blocks after eligibility cut the **query CPU** by about
70% in both mixed-load cohorts. The 95th percentile time from inclusion to
observation rose from **60 to 90 logical seconds**. At 256 transfers per block
the two policies issued exactly the same requests and had no structural
difference in scan counts. These results concern local confirmation reads.
They do not establish a chain throughput gain, finality or execution authority.

## Recheck the supplied observations

From the project root with Python 3.11 or later, run the following commands.

```sh
d=tests/experiments/confirmation_native_schedule
python3 -B "$d/verify.py"
python3 -B "$d/test_verify.py"
```

[The verifier](verify.py) imports the [independent schedule model](../confirmation_schedule/schedule.py)
and checks its source digest. It reconstructs each request, transaction index
range, body count, ancestry count, eligible height, query order, cumulative CPU
accounting, disjoint wall intervals and observed delays. It checks the complete
stdout digest of each run and reproduces [the summary](summary.json).
The receipt hashes provide consistency checks. Repeating the native experiment
is required to independently observe the Rust assertions.

## Experiment

These 16 fresh Linux processes use the same unmodified, default-feature Node
library. Each opens one temporary development SQLite owner with one worker,
creates blocks locally and admits and activates them with the original code.
There is no network or live account. The setup reuses only the public transfer
constructor from [the two-node development fixture](../two_node_replay/replay.rs).
The [runner](run.py) checks the source file digest before taking that function.
It separately links [a caller](observer.rs) using the locked Cargo test profile.
The receipts include the library digests, compiler version, build flags and
assertion settings. The Node library has optimization level three, debug
assertions and overflow checks. No native project source or lockfile is edited.

Each branch has 64 populated blocks and eight empty successors. The fixture uses
the development genesis timestamp plus ten seconds per height. This is an
accelerated logical clock. Every block has the configured target and contributes
two work units. The caller checks the native expected target, header timestamp,
height and cumulative work. The owner closes and reopens after heights 16, 32,
48, 64 and 72, verifying equality of its active state and selected tip.
The first four heights are retarget boundaries with unchanged target. Depth six
and additional work twelve coincide on this branch. No differing-work case was
measured here.

The client uses the known inclusion height only to schedule requests. The
[original Node confirmation path](../../../trillionnium/crates/trnm-pon-node/src/store.rs)
performs the actual checks. For each response the caller verifies transaction
identity, included and observed blocks, heights, observation time, depth,
additional work, required work, the joint confirmation policy and absence of
reorganization, finality and execution authority. Every client sees each
transaction once. The mixed fixture also includes a separate check at depth
five, where all 240 responses are unconfirmed. No synthetic confirmation result
is substituted for a native response.

### Mixed transfers

The mixed example repeats one, two, four and eight signed transfers per block
sixteen times, for 240 distinct transfers. Six runs use Legacy and six use
AuthenticatedV1. The order of the two owners alternates by rotation. Each run
cycles the query order by height and rotation. All 12 runs produced the same
tip sequence, transaction IDs and query heights. Repetitions add timing
observations to one transaction set.

The online clients send a full batch immediately or wait up to W blocks after
the oldest eligibility height. The mixed fixture has at most 15 eligible items
in any four-height window. Its caller therefore only needs the deadline rule.
The backward W2 reference assumes knowledge of the final arrival height.
Each row below counts 240 successful confirmations with 64 body checks.
CPU columns are medians of the six within-process query totals per owner.
Logical time uses nearest-rank p95 and includes the required six successors.

| Client | Calls | Links | Mean logical s | p95 logical s | Legacy CPU ms | AuthenticatedV1 CPU ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| W0 | 64 | 2,464 | 60.000 | 60 | 44.127 | 54.125 |
| W1 | 32 | 1,248 | 63.333 | 70 | 22.969 | 28.197 |
| W2 | 22 | 891 | 70.208 | 80 | 17.079 | 20.995 |
| W3 | 16 | 640 | 67.333 | 90 | 12.905 | 15.895 |
| Backward W2 | 22 | 847 | 69.708 | 80 | 16.800 | 20.475 |

W3 used less query CPU than W0 in 12 of 12 pairs. The median within-process
ratios were 0.295849 for Legacy and 0.295907 for AuthenticatedV1. W3 happens
to align with high-volume releases in this example, so its mean wait is lower
than W2. Backward W2 visits 44 fewer links than online W2. One AuthenticatedV1
trial nevertheless used 1.093 times the online CPU. A link count alone cannot
determine the runtime of a call.

The following phase totals are process medians in milliseconds. Make includes
transaction creation and signing. Admit includes activation. The loop includes
all six clients, five reopens, checks and logging overhead. The individual
medians need not sum to the median total.

| Owner | Make CPU | Admit CPU | Reopen CPU | Loop CPU | Loop wall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Legacy | 131.490 | 968.470 | 30.808 | 1,368.810 | 1,368.891 |
| AuthenticatedV1 | 140.526 | 1,336.569 | 73.905 | 1,836.213 | 1,836.372 |

For each transfer the harness also measured the wall interval from activation
of its included block to return of its confirmation request. The median of the
six per-run mean intervals went from 117.772 to 132.992 ms for Legacy and
156.440 to 175.684 ms for AuthenticatedV1 from W0 to W3. These intervals include
all intervening fixture work and other clients. They omit pre-inclusion delay
and cannot represent real ten-second block pacing or independent-client latency.

### Uniform transfers and the 256-pair cap

[The uniform runner](volume.py) generates a second caller from the first in a
temporary directory. It selects only W0 and W3 and adds the full-batch rule.
The original per-response checks and five reopens remain. Each volume has two
Legacy runs with opposite starting rotations. The transaction count, ordered-ID
digest and branch tips agree within each volume. Each caller checks every ID
and requires each item exactly once per policy. The saved uniform receipts
retain index ranges and a digest of all ordered IDs instead of individual IDs.

| Transfers per block | Total per run | W0 calls | W3 calls | W3 links | W3 body checks | W3 mean logical s | Paired W3/W0 CPU range |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 96 | 6,144 | 64 | 24 | 952 | 80 | 71.667 | 0.560–0.580 |
| 256 | 16,384 | 64 | 64 | 2,464 | 64 | 60.000 | 0.957–1.001 |

For both volumes W0 has 2,464 links, 64 body checks and 60 logical seconds.
At 96 transfers per block, batch boundaries split bodies, increasing the total
body checks from 64 to 80 even as link checks fall. At 256, W0 and W3 use
identical ranges and observation heights. The timing difference changes sign
across the two runs. Uniform and mixed fixtures reuse public development inputs.
Do not add their counts as independent transfers.

## Receipts

[Mixed](observations/mixed/receipts.json) and [uniform](observations/uniform/receipts.json)
receipts identify the corresponding numbered CSV files. Times are nanoseconds.
CPU is process CPU time and wall is monotonic elapsed time. CSV field order
after the row tag is as follows.

- `p` gives owner and rotation.
- `b` gives height, count, tip, encoded bytes, make CPU and wall, admit and
  activate CPU and wall, then the wall time of activation relative to loop start.
- `q` gives client, height, first and exclusive final transaction index,
  ancestor links, distinct bodies, confirmed count, CPU, wall and return time
  relative to loop start. Query timing covers the native call only.
- `r` gives reopen height, CPU, wall and relative return time.
- `e` gives total loop CPU and wall before the terminal identity report.
- `i` gives transaction index, inclusion height, transaction ID and observed
  heights for early, W0, W1, W2, W3 and backward W2. Mixed trials share the
  byte-identical suffix in [items.csv](observations/mixed/items.csv). Append
  that file to the individual run CSV to reconstruct its original stdout.
- `v` gives uniform volume, total transaction count and ordered-ID digest.
  The uniform CSV already contains the entire stdout.

## Repeat native collection

Use a Linux checkout, a compatible Rust toolchain, cached locked dependencies
and normal native build prerequisites. The supplied build used Rust 1.95.0.
Choose a new scratch directory and run these commands from the project root.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/confirmation_native_schedule
out=$(mktemp -d)
export CARGO_TARGET_DIR="$out/target"
python3 -B "$d/run.py" --out "$out/mixed"
python3 -B "$d/volume.py" --out "$out/uniform"
python3 -B "$d/verify.py" "$out" > "$out/summary.json"
```

Both runners use locked offline Cargo builds and limit Cargo to two jobs.
They create new result directories, use one temporary process at a time and
stop on a failed native check. Rebuilds may have different artifact hashes
and timings. Recompute the new receipts together. A successful run does not
qualify Growth storage, changing targets, a competing branch, clock deferral,
resource sufficiency under concurrent load, model improvement or public release.
