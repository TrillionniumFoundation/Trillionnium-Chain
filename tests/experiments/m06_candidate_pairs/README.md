# Same-host comparison of two M06 release builds

**No large change in execution time was observed between these revisions.**
With four workers and the ordinary account-conflict hint, the median
paired ratios for V10b divided by the main-based build were 1.019,
0.984 and 0.990. The direction varies by cohort. Earlier trials on other
hosts and builds cannot establish a revision effect.

## Two separate comparisons

[Main-based source](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/984ab6ad177ad2cdf275f7890b427a0ae957b1a1)
and [main](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e)
have the same trillionnium tree, 30663bb31803fd1fe41c4e4a07c8b8626c3c54cd.
[V10b](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c)
has tree 8a3fb7a13dd70622d9f1b7d37369086dac0b2aeb there. The complete
trees, M06 crate and Cargo.lock differ. In both builds, the repeated
sender test file has blob 403730efad406a142fef19f9242caf2dd8b867af and
pon_executor.rs has blob 612e56d7412c82c8d2538d7da31effef7740def0.
[The native test](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/repeated_sender_tests.rs#L360)
checks the full state, ordered receipts, commitment, signature count,
worker count and unchanged parent for 256 signed transactions.

Within each process, the test alternates the account-conflict hint
and its full speculation reference. The latter speculates on 256
transactions and reexecutes 255. The hint speculates on one and
reexecutes none. Both verify all 256 signatures. Each process records
84 rows, including 12 warmups, across the three sender counts.
Each entry in the following table uses 96 non-warmup pairs per build.
A ratio below 1 favors the hint. This is a **policy comparison**.

| Senders | Main hint wins | Main hint / reference | V10b hint wins | V10b hint / reference |
|---:|---:|---:|---:|---:|
| 2 | 60 | 0.9911 | 71 | 0.9849 |
| 64 | 70 | 0.9610 | 77 | 0.9575 |
| 256 | 96 | 0.9322 | 93 | 0.9370 |

For the **revision comparison**, each unit consists of two entire
processes, one per build on the same shared Linux x86-64 machine.
The build order was AB, BA, BA, AB, repeated twice, where A is main-based.
For each sender count we compare the median hint time in one process
with the median hint time in the paired process. Earlier and later
split by when V10b ran within its pair. The last column shows the range
of medians after removing one pair at a time. It has no statistical
confidence interpretation.

| Senders | V10b lower / 8 | V10b / main | Earlier | Later | Omit one pair |
|---:|---:|---:|---:|---:|---:|
| 2 | 4 | 1.01866 | 0.95886 | 1.07599 | 0.99153–1.04579 |
| 64 | 5 | 0.98435 | 0.99887 | 0.96857 | 0.98321–0.98548 |
| 256 | 7 | 0.99016 | 0.99234 | 0.98747 | 0.98721–0.99312 |

The 2-sender direction changes with run order. For 256 senders the
reference also became faster, with a median ratio of 0.98186. These
numbers cannot isolate one source change or establish equivalence.
The [worker-count comparison](../v10b_executor_scaling) varies a
different factor. No results here measure Node admission, durable
commit, network confirmation or independently accepted useful work.

## Repeat with the same binaries

The [second run](repeat.json) repeated the same 16-process schedule
using [run.py](run.py). All 1,344 additional rows passed the same checks
with unchanged state commitments. The 64-sender direction reversed.
The 256-sender comparison was similar across runs, about 1% lower
with the candidate. Both runs share the host and binaries. Repetition
does not establish independent samples.

| Senders | V10b lower / 8 | V10b / main | Earlier | Later | Omit one pair |
|---:|---:|---:|---:|---:|---:|
| 2 | 3 | 1.01065 | 1.02202 | 1.00205 | 1.00628–1.01501 |
| 64 | 3 | 1.04517 | 1.02735 | 1.06664 | 1.02665–1.06369 |
| 256 | 7 | 0.98991 | 0.98533 | 0.99425 | 0.98604–0.99379 |

## Evidence and reproduction

[Records](records) contain the original standard output of the 16
matched processes of the first run and a separate [five-process pilot](pilot.json)
on V10b. The latter used the [earlier caller](../m06_paired/paired_m06.py)
and is kept out of every matched result. Its first harness comparison
also included the Recorder's start and finish lines on the live side.
Two readbacks of the same retained receipts agreed byte for byte.
The pilot and all 32 paired processes went through Recorder and the
original binary, process and standard output checks on the host.
The local paths in those receipts remain private. [Build and output
digests](builds.json) bind the retained observations. The offline check
reconstructs cohorts, ordering, counts and agreement across 21 complete
outputs per run including the same five pilot files. The [repeat directory](repeat) adds 16 new files, making 37 distinct outputs. It cannot authenticate machine identity or a process exit.

From this directory, using the experiment checkout.

~~~sh
python3 -B test_compare.py
python3 -B compare.py | cmp - summary.json
~~~

For a new run use separate clean source trees and isolated Cargo targets.
Run the following once per revision with its own source and target paths.
Keep the JSON and original build logs locally.

~~~sh
cd "$SOURCE"
bash scripts/project-preflight.sh --audit
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_TARGET_DIR="$TARGET"
cargo test --manifest-path trillionnium/Cargo.toml --locked --offline \
  --release --lib -p trnm-mvcc-fee --no-run --message-format=json > "$STREAM"
~~~

Use the test executable of trnm_mvcc_fee from each successful Cargo
stream, checking both profiles against [builds.json](builds.json).
From the experiment directory with the original formal and scripts
dependencies available, use a new destination outside either source tree.

~~~sh
python3 -B run.py --main "$MAIN_TEST" --v10b "$V10B_TEST" --destination "$OUTPUT"
~~~

[run.py](run.py) reproduces the dispatch sequence, preserving receipts
and writing observations.json. The first paired data were collected by an
equivalent host loop over the two original caller functions. The caller
takes trusted local binaries. It does not identify their source revisions
or infer Cargo settings from an executable name. Only compare like
profiles. Expect different clock values and digests across new runs.
