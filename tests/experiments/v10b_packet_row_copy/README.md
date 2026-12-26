# Avoiding an owned packet copy on exact V10b arithmetic hits

**Keep the original reader.** Borrowing the current SQLite BLOB avoided an owned Rust payload copy on 18,976 or 15,848 exact hits per process. Only two of eight process pairs finished sooner. At 256 transfers the first arm in each pair won all four times, regardless of which code it ran. This experiment does not establish a robust throughput gain.

All 16 processes reproduced the two earlier 128-block histories. Each had 384 history verifications, 128 checked parent applications, 128 publications, 128 admission commits and 128 activation commits. All 4,096 observed phases agreed on the 52 non-time fields and all three pools' snapshots at each of 2,048 heights. No history walk was removed.

This is a local development comparison on the [V10b revision](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c), with one change confined to the private `native_block_with_cache` reader in an isolated copy. The unmodified baseline and the experimental build have the same starting revision. The experimental artifact has its own source digest. It has no production or consensus approval.

## Why keep three history walks?

The [longitudinal replay](../v10b_history_scaling/) found that three complete walks accounted for over 95% of the logical packet bytes presented to the receiver cache at 128 blocks. In an ordinary direct append, the [publication check](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L1005) starts at the new block. The [pre-commit check](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L5394) still starts at the old active parent. Both run within one admission writer. Activation [updates the active tip](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L6359) and [verifies the new history](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L6169) under a separate writer.

The first two walks have a common suffix of ancestors. A shared transaction by itself does not license replacing the second walk. The existing [post-write scope](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/post_write_readback.rs#L89) restricts what a verified graph can supply. Its [current-scope checks](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/post_write_readback.rs#L365) can disable reuse or refuse a changed epoch. The [storage contract](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/protocol/pon-nakamoto-v1/details/NATIVE_AUTHENTICATED_STORAGE_V1.md#L577) retains actual history, current SQL row, complete-state and cancellation obligations. A previous success alone cannot reproduce the sequence of actual SQL conversions, callbacks, errors and local resource checks. A later transaction or [restart](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L2320) must independently revalidate.

A separate pool of overflow packet results was also ruled out. The three [original pools](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L31) have independent entry and charge limits. Unused record or delta space gives no authority to retain extra packets. The experiment keeps 64 entries and 4 MiB per pool, the 12 MiB aggregate software limit, immutable retention policy and unchanged pool counters. These software charges have no interpretation as peak RSS.

## Data flow of the isolated change

[prepare.py](prepare.py) generates a diff against only `trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs`. It checks the exact old and new content, runs repository preflight and refuses unrelated changes when applying it. The public Node sources in this branch are untouched.

| Case | Source of bytes | What still happens |
| --- | --- | --- |
| Genesis, no cache, NULL or other SQL type | Original typed column conversion | Original genesis, presence and type checks |
| Non-genesis BLOB with a cache | A safe borrowed view of column 3 in this same live row | Original projection and column order, state and work conversions, then the [exact cache comparison](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L305) |
| Miss | Copy this borrowed BLOB into an owned vector before the row ends | Original decoding, header and transaction checks, packet digest and bounded retention |
| Exact hit | The original cache returns its existing arithmetic after comparing complete current bytes | Original header, transaction root, state, parent relation and cumulative work checks. The already-retained key needs no duplicate insertion attempt. |

The SQL cursor is released before the subsequent parent query. The guarded BLOB view never escapes the row callback. Only previously computed arithmetic for the same key and bytes can be returned. The original [retention guard](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L75) refuses an existing key, with no eviction or user callback between lookup and the earlier redundant offer. A missing owned buffer on the miss path still returns the original missing-packet error. No new cache, unsafe block, algorithm, schema, trust assumption, callback path, recovery shortcut or transaction policy was introduced. The timing difference includes the altered row handling and the omitted duplicate offer. It cannot be attributed solely to allocator behavior.

## Work and byte accounting

Each fresh replay uses the unmodified caller from [v10b_history_scaling](../v10b_history_scaling/), a Legacy producer and an AuthenticatedV1 receiver with eight configured workers. Each trace comprises eight 16-block cycles of ten populated blocks and six confirmation blocks. Every process repeats the exact earlier ordered packet history, current target, both-store full state and reward checks, transaction responses at depths five and six, all restored packet comparisons and reopened confirmations. The two workloads contain 5,120 and 20,480 distinct confirmed transfers per history.

[compare.py](compare.py) reconstructs each exact stdout with the shared histories, checks each process digest and verifies the native timer boundaries. For every height and each phase it compares all 52 non-time fields to the original trace. It also checks the three absolute pool snapshots per height. These fields include the amount of logical data read, exact hit and computation counts, parent binding, history walks, publications and both commit sites. The [receipt](observations/receipt.json) identifies the two library sets. The auxiliary [samples](observations/sample-0.z64) use the earlier independent zlib and base64 format with a length and digest.

| Batch | Cache calls | Hits | Logical bytes | Bytes at exact hits, bounded |
| ---: | ---: | ---: | ---: | ---: |
| 64 | 25,787 | 18,976 | 1,493,292,556 | 1,068,476,864–1,143,705,536 |
| 256 | 25,787 | 15,848 | 2,143,181,836 | 1,139,906,464–1,509,772,192 |

For each admission or activation let H and M be hits and misses, V be total bytes, E = 49,508 and D = 201 times the batch size. Only packet lengths E and E+D occur here. Thus `F = (V − E(H+M))/D` packets are populated. Between `max(0,F−M)` and `min(F,H)` of those can be hits. Multiplying each endpoint by D and adding EH bounds bytes on hit calls. Summing independent bounds gives the table. These are source-level BLOB payloads for which the temporary reader can avoid an owned copy. Neither actual memory-bus transfers nor SQLite page traffic were instrumented. Every retained SQL byte obligation remains.

The early window (heights 33–48) was selected before timing comparison because the prior trace places 99.17–99.34% and 99.07–99.54% of the two workloads' packet input volume on exact hits. At heights 113–128 their shares fall to 48.11–56.13% and 27.30–49.71%. These two windows cover the same transfer schedule. Even if the early packet stage improves, a whole-receiver or whole-process benefit requires its own evidence.

## Timing and limitations

Each row shows separate medians of four process totals in milliseconds and the median of their paired baseline / borrowed ratios. The two window rows cover 16 heights each. Other rows cover the complete run. Four pairs per load were interleaved in the [fixed order](measure.py), with each build going first twice per load.

| Batch | Scope | Baseline ms | Borrowed ms | Median ratio | Borrowed faster |
| ---: | --- | ---: | ---: | ---: | ---: |
| 64 | Packet, 33–48 | 58.90 | 51.69 | 1.0352 | 3/4 |
| 64 | Packet, 113–128 | 280.98 | 289.04 | 0.9795 | 2/4 |
| 64 | Packet, 1–128 | 994.24 | 994.06 | 0.9921 | 1/4 |
| 64 | History verification | 2,938.14 | 2,962.13 | 0.9942 | 1/4 |
| 64 | Publication | 1,515.92 | 1,523.56 | 0.9965 | 2/4 |
| 64 | Receiver | 5,130.37 | 5,155.36 | 0.9952 | 1/4 |
| 64 | Process elapsed | 10,967.57 | 11,115.20 | 0.9871 | 0/4 |
| 64 | Process CPU | 11,780.86 | 11,937.74 | 0.9905 | 0/4 |
| 256 | Packet, 33–48 | 75.27 | 74.48 | 1.0006 | 2/4 |
| 256 | Packet, 113–128 | 611.19 | 614.22 | 0.9935 | 2/4 |
| 256 | Packet, 1–128 | 2,075.36 | 2,034.77 | 1.0335 | 3/4 |
| 256 | History verification | 4,137.44 | 4,113.56 | 1.0183 | 2/4 |
| 256 | Publication | 2,015.24 | 1,986.09 | 1.0230 | 2/4 |
| 256 | Receiver | 7,022.71 | 6,947.44 | 1.0169 | 2/4 |
| 256 | Process elapsed | 16,057.31 | 16,003.44 | 1.0145 | 2/4 |
| 256 | Process CPU | 18,688.80 | 18,659.54 | 1.0121 | 2/4 |

The early packet stage was faster on the borrowed build in five of eight pairs. In the late window it was faster in four of eight. The earlier two unmodified 64-transfer trials themselves differed by a factor of 1.089 in early packet time. Their full-history packet times differed by a factor of 0.999. This is context about host variability, excluded from the paired comparison.

At 256 transfers, whole-process ratios when the borrowed build went first were 1.0472 and 1.0464. When the baseline went first they were 0.8833 and 0.9827. The receiver alone had the same directional split. At 64 transfers no process pair improved. Neither the high-hit segment nor the amount of logical copying avoided predicts a reliable end-to-end gain here.

The baseline library digests match the earlier replay. The copy build used a different checkout and build target. Of the six linked library digests only `hex` matched between these two builds. The measurement records identical Rust versions, flags, Cargo profiles and original public-source revision, plus the single reader diff. Different build paths, binary layout and process order remain confounders for small timing differences.

Receiver sums both external admission and activation calls on the receiving owner. Packet includes all native packet stage observations during those calls, including genesis handling and parent reads. History and publication have nested packet work and overlap each other. Never add the component durations. Whole-process elapsed time includes startup, both owners, packet creation, probes, observer checks, signed transfers, final recovery and queries. CPU covers the whole child process including workers. The [summary](summary.json) retains individual base / copy wall ratios. Each paired ratio divides the unmodified duration by the experimental duration within the same load and pair. Above one favors the experimental path. Ratios and per-arm durations are aggregated separately.

[inventory.json](inventory.json) lists exact source, metadata, original historical input, encoded sample, original sample and reconstructed stdout digests. Each sample belongs to one named arm and one pair. This inventory excludes independent Rust test runs. The five offline Python tests cover the finite length bounds, input identities, absolute cache status, pairing and native results. The optional source comparison recomputes the complete modified reader digest and checks the boundary of the change. The native Node library test suites are separate from this comparison.

This experiment concerns the specified Linux builds and repeated local histories. Shared-host scheduling, compiler layout and timing noise can affect such differences. Neither a finite equivalence run nor the source argument establishes all possible storage failures, production throughput, protocol finality or independent useful training. The number of history reads still grows with the length of the chain. Any design that would replace a complete walk would need a different validation argument, including callback, cancellation, recovery, version and owner boundaries.

## Reproduction

Run the retained checks from the repository root with Python 3.11+ and the three sibling experiments present.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_packet_row_copy"
python3 -B "$d/test_rows.py"
python3 -B "$d/compare.py" | cmp - "$d/summary.json"
python3 -B "$d/inventory.py" | cmp - "$d/inventory.json"
```

With a clean checkout of the exact V10b revision set V10B to its absolute root. The first two commands below only display the generated diff and validate its scope. For a native run set COPY to a separate, disposable, clean detached V10b checkout with ordinary independent files. Both checkouts must pass the repository's audit preflight. Only COPY is patched. The two Cargo targets must be distinct. The original baseline may reuse its successful Cargo JSON stream and libraries.

```sh
set -eu
python3 -B "$d/prepare.py" "$V10B"
python3 -B "$d/test_rows.py" --source "$V10B"
test "$V10B" != "$COPY"
python3 -B "$d/prepare.py" "$COPY" --apply-to-copy
work=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
build_node_library() {
  (cd "$1" && bash scripts/project-preflight.sh --audit)
  (cd "$1/trillionnium" && CARGO_TARGET_DIR="$work/$2" cargo build \
    --profile test --lib -p trnm-pon-node --locked --offline --message-format=json) > "$work/$2.jsonl"
}
build_node_library "$V10B" base
build_node_library "$COPY" copy
python3 -B "$d/measure.py" --base-root "$V10B" --base-json "$work/base.jsonl" \
  --copy-root "$COPY" --copy-json "$work/copy.jsonl" --out "$work/pairs" --pairs 4
python3 -B "$d/compare.py" "$work/pairs"
```

Repeat the original native history arithmetic controls on both builds as a separate check. Keep their results and any limitations distinct from the replay timings.

```sh
test_history_reader() {
  (cd "$1" && bash scripts/project-preflight.sh --audit)
  (cd "$1/trillionnium" && CARGO_TARGET_DIR="$work/$2" cargo test \
    --offline --locked -p trnm-pon-node --lib store::native_authenticated::history_arithmetic::tests:: \
    -- --test-threads=1)
}
test_history_reader "$V10B" base
test_history_reader "$COPY" copy
```

## Separate native control results

[Library receipts](library.json) preserve the final outer libtest totals and the names of all nine passing history arithmetic tests in each arm. Both builds ran the unfiltered library with two test threads in the offline locked test profile. The unchanged arm had 1,661 passes, one failure, and 42 ignored. The copy had 1,662 passes and 42 ignored. The unchanged arm failed the live observer test that expects to see a row lock while another thread takes a snapshot. Eight single-test retries on that same unchanged executable passed. A previous unmodified library run also passed that case. The difference between the two full runs gives no evidence of a correction from borrowing packet rows. The candidate changed only the history reader. Neither execution changes the timing analysis or qualifies throughput.
