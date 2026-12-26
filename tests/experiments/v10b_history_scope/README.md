# Can two history checks share one walk?

**Keep the three complete walks.** On ordinary direct appends the first two calls share an unchanged writer scope and a large identical suffix. Their active nominations and graph-consumption state differ. The second invocation still has its own row reads, progress positions and final checks. Activation is a separate transaction. Ordered extraction on a fixed read transaction can be studied independently. It does not authorize removing a live walk.

This is an isolated observation of the public V10b development Node at [7f00287d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). See the [plan](PLAN.md), [source additions](setup_scope.py) and [external caller](generate_scope.py). No primary repository sources are changed by the experiment.

## Original state transitions

1. After the final authenticated commitment write, [publication](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L983) compares the new state and walks from child h through genesis. This operation returns its existing private PostWriteReadback to the admission writer.
2. The [admission tail](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L5357) then reads current deltas, packet, both states and ancestry. [The final active check](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L3077) nominates the still-active h−1, validates its persisted state and tip and walks from that parent through genesis. The original final active selection, slot, consumed-scope check, callbacks, writer check and persistence commit remain.
3. Only after successful admission does [direct activation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L6333) apply deltas in a separate writer. It updates active tip and generation and inserts the event. Its pre-commit check nominates h and walks from h. Full activation checks, commit and recovery remain.

[The existing scope contract](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/post_write_readback.rs#L86) allows narrowly scoped account graph reuse after current inputs are checked. It supplies no record binding or database read. The [native history reader](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs#L129) rebinds and rereads typed rows at every invocation. The [storage specification](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/protocol/pon-nakamoto-v1/details/NATIVE_AUTHENTICATED_STORAGE_V1.md#L577) preserves progress and post-write integrity requirements.

## What was compared

The traced observer assigns non-authoritative invocation serials at the existing private scope constructor. It records the already executed [current checks](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/native_authenticated/post_write_readback.rs#L365) and the existing nominated role. It makes no extra owner or schema decisions. The [original scope predicate](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-sqlite-io-boundary/src/transaction_scope.rs#L83) checks the same connection, transaction, writer and no intervening observed write. It does not prove general immutability outside the Node's controlled SQL graph.

The [diagnostic](observe.rs.in) retains a private comparison stream only during a measured admission. It excludes the opening child's own loop iteration. It compares every event in the second walk in sequence and consumes the entire suffix. Events comprise the current block ID, explicit progress positions, typed record ID and bytes, block lookup ID and complete projected row, parent ID and height/work row, actual delta block ID and typed key/before/after values, and genesis snapshot bytes. Delta lengths are checked by the original SQL path. The second walk uses the actual fresh values throughout. The diagnostic stream is never read by the validator and is dropped before activation. It incurs additional copies, memory and timing overhead outside the original arithmetic pools. This is a test instrument, never a validity cache.

The comparison ends at the call to the final genesis state verifier. Its separate complete state, account graph and callback behavior remains in the original code. No claim is made that those actions, the surrounding ancestry calls, cancellation outcomes or durable commits can be substituted. A separate activation trace counts the same positions and amounts without receiving the earlier comparison data. The traced and control processes keep the original 72 owner fields per phase. All 52 non-time fields and three pool snapshots are checked at each height. The control uses the same binary with the event log disabled.

## Observed overlap

The [original fixture](../v10b_reserved_horizon/) uses a Legacy producer and AuthenticatedV1 receiver. Long processes start with 128 blocks and receive 320 more at the original 160 ms schedule. There are 256 legitimate transfers on ten blocks per sixteen and six empty successors. Every process checks normal targets, state and confirmation conditions, including both depth and accumulated work. Four handovers validate pending and confirmed requests. A long run confirms 51,200 new transfers and rechecks all 71,680 including the initial history. The extra comparison work is diagnostic. It is not a throughput improvement.

The 16+64 short process matched 45,572 events. The [long traced run](summary.json) matched 1,418,160 events over the 320 admission pairs, with the following role observations throughout.

| Walk | Scope at entry | Previously consumed graph | Active nomination |
|---|---|---|---|
| Publication | Admission writer | No | None |
| Final active check | Same admission scope | Yes | Prior active parent |
| Activation check | New writer scope | No | New active child |

The original scope checks bracketed the two admission walks with no reported eligibility loss. The nomination and consumption changes are internal scope state even where the SQL suffix is identical. The earlier and later admissions and each separate activation used distinct scope serials.

| Measured item | Three loops | Matched second loop |
|---|---:|---:|
| Block positions including genesis | 277,600 | 92,320 |
| Record loads | 554,240 | 184,320 |
| Explicit progress positions | 1,110,400 | 369,280 |
| Typed delta rows | 1,766,960 | 587,600 |
| Packet payload bytes | 22,685,256,320 | 7,544,329,600 |

The [aggregates](summary.json) also distinguish enclosing Node counters, the sampled process high water, process CPU and each logged interval. Timings with the event comparison include extra work and deliberately truncated loop timing before the final genesis verifier. They are unsuitable for estimating speedup from removing any of the calls.

## Why the observed suffix does not eliminate another call

For this direct append sequence, a walk from height d visits d+1 records as current and d additional parent commitments. The two admission walks and the activation walk therefore visit (3h+2) loop positions and perform (6h+1) commitment loads inside those loops. The second walk accounts for h loop positions and (2h−1) loads. These counts exclude other calls outside the loop, including the separate verification at genesis. The original owner counters retain those additional calls.

For consecutive heights n+1 through n+N, the overlapping loop positions total

    S = N (2n + N + 1) / 2.

There are 3S + 2N positions in all three loops. Even eliminating the overlapping positions under a hypothetical new contract would leave 2S + 2N. That is still quadratic in N for a fixed starting height. The existing contract requires the second observations. It does not grant that hypothetical reduction.

Within the measured loop, a current block with k deltas has one history callback, an entry and exit for the delta scan, an additional callback for each full group of 256 rows and the final delta-root callback. This gives 4 + floor(k/256) distinct positions. The second walk occurs later, after current state and ancestry checks. Its callbacks can observe new elapsed time even if the rows remain identical. A prior successful walk does not visit any of those later positions. Merely replaying the callbacks would still omit required fresh SQL reads, typed checks and real costs. A shared implementation must preserve that order, the original cancellation behavior, every integrity check and both transaction boundaries. No measured authority allows treating prior success as a substitute.

This argument applies to the present APIs. It does not prove that every future implementation must issue exactly the same number of SQL statements. A redesigned read interface might eventually group work within one explicitly defined observation boundary. The separate experiment below measures data extraction under narrower assumptions.

## Independent extraction on the reopened ledger

[The separate benchmark](batch.rs.in) starts only after both stores have reopened, all archived packet bytes have been checked and the last pending or positive responses have been revalidated. The receiver opens one additional transaction, executes SELECT statements only, then checks the active selection and state again. The extracts never supply a value to the live checks. The short ledger ends at height 80. Both long processes end at height 448.

The input is the full known tip-to-genesis ID sequence from the verified archive. For a walk from H, the four classes are 2H+1 commitment positions, H+1 block positions including genesis, H parent lookups, and H+1 delta ranges. The record sequence includes the earlier parent lookup and the later self lookup individually. A missing delta range contributes no returned row. The standalone genesis snapshot and final account/state verification remain outside this projection comparison.

Width 1 uses the original point SQL. Widths 8 and 32 add a bounded ordinal VALUES relation to the original selected expressions. The result order is by input ordinal and then by the original delta key within each range. This preserves duplicate keys. Every measured result is compared against a separately extracted original typed result including ordinal, optional presence, payloads and projected delta lengths. No schema, index, persistent cache or host setting is changed.

Within each class the driver warms all three variants, then measures every permutation exactly once. Time includes statement cache lookup, bindings, SQL stepping, typed conversion and materialization. It excludes initial query string construction and subsequent equality checks. Each arm materializes full class results for comparison, unlike the live streaming validator. In particular, both point and grouped reads in this experiment use the same dedicated result-collection harness. Width 1 is the point-query benchmark baseline. Its timing cannot be substituted for a native verification call.

[The width rule](HELD_OUT.md) was fixed after the short measurement while neither long result was available. It chooses the lowest summed short-run time in each class. This selects 32 for records, 1 for blocks, 32 for parents and 8 for deltas. [The holdout check](held_out.py) tests the rule on the two subsequent long processes and enumerates all 81 choices in retrospect. The sum of per-class minima is optimal for this additive replay because every term depends solely on its own width. Reusing a statement cache, I/O or application state across interleaved classes might change that result in a running service.

### What the timings permit

The tables below use medians across six balanced orders. Each total is the median of six per-round sums of separately timed scans. A mixed total is an accounting projection over those measured scans. The experiment never ran a mixed interleaved validator. [The full timings](extraction.json) report twice the median in integer nanoseconds and distinguish per-round wins from aggregate ratios. The [selection results](held_out.json) preserve the original widths and the retrospective comparison.

| Final ledger | Point (ms) | Width 8 (ms) | Width 32 (ms) | Short rule (ms) |
|---|---:|---:|---:|---:|
| 80, short | 5.859 | 3.092 | 5.381 | 2.820 |
| 448, control | 34.472 | 22.897 | 33.551 | 20.885 |
| 448, traced | 33.792 | 21.961 | 32.111 | 19.989 |

| Projection, traced H = 448 | Key positions | Typed rows | Point (ms) | Width 8 (ms) | Width 32 (ms) |
|---|---:|---:|---:|---:|---:|
| Records | 897 | 897 | 2.310 | 1.416 | 1.045 |
| Blocks | 449 | 449 | 13.082 | 14.586 | 25.540 |
| Parent metadata | 448 | 448 | 1.111 | 0.665 | 0.532 |
| Deltas | 449 | 2,872 | 17.271 | 5.334 | 4.962 |

The long scans returned the same 4,666 typed rows in each arm. Points issued 2,243 statements, width 8 issued 283 and width 32 issued 73. Summing the predetermined class selections gives 549 statements. Across six orders, the summed selection took 61.01% and 59.05% of the corresponding original aggregate time. It beat points in every long round. The retrospective minima on both long processes selected 32 for deltas. Two of 81 additive choices had lower total time than the preselected rule in each long process. The original short choice remains in the primary result.

Wider batches were consistently slower on full blocks at width 32. Across the two long processes width 8 also lost 11 of 12 block rounds. A smaller statement count alone gives no latency guarantee. The post-recovery result supports testing grouped narrow projections in independent read-only reporting. It does not justify grouping future blocks ahead of cancellation points in a native verifier.

The long control and traced processes used 137.455 and 142.878 CPU seconds including setup and the separate extraction experiment. Whole-process elapsed times were 125.268 and 131.855 s. Maximum observed process RSS was 261,856 and 272,464 KiB respectively. The compiler job peaked at 1,764,592 KiB. The comparison stream is additional experimental working memory outside retained cache charges. These runs share a host, give no statistical service guarantee and do not establish production memory qualification.

### Remaining implementation obligations

An eventual batch reader in a live verifier must derive its keys from checked ancestry, preserve bounded memory, SQL type and length ordering, first errors, all current reads and exact callback sites, and account for actual costs. This benchmark begins with known valid keys, materializes complete typed result vectors and checks equality on valid data only. Neither exceptional inputs nor partial cancellation were tested. The observed savings therefore apply to this fixed extraction task. The current admission and activation rules and full-history complexity remain unchanged.

## Reproduction

Use Python 3.11+ and keep sibling experiments. V10B is a clean detached checkout of the pinned revision. Omit the source argument for readback without a checkout. The final command displays the isolated diff.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_history_scope"
python3 -B "$d/verify_scope.py" "$d/observations"
python3 -B "$d/test_scope.py" --source "$V10B"
python3 -B "$d/analyze_walks.py" | cmp - "$d/summary.json"
python3 -B "$d/analyze_walks.py" --table extraction | cmp - "$d/extraction.json"
python3 -B "$d/held_out.py" | cmp - "$d/held_out.json"
python3 -B "$d/setup_scope.py" "$V10B"
```

Native reproduction uses Linux, Rust 1.95.0, offline locked dependencies and a disk-backed temporary root DISK. COPY must be a separate, clean detached checkout of the same revision with independent files. The setup touches only the two disposable copies of the reader and its private readback module. Compilation uses one job and a fresh target directory. The allocator setting is build-only.

```sh
set -eu
test "$COPY" != "$V10B"
python3 -B "$d/setup_scope.py" "$COPY" --apply-to-copy
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
work=$(mktemp -d "$DISK/history-scope-XXXXXXXX")
(
    cd "$COPY/trillionnium"
    MALLOC_CONF="narenas:1,dirty_decay_ms:0,muzzy_decay_ms:0" CARGO_TARGET_DIR="$work/target" cargo build --locked --offline --profile test \
        --lib -p trnm-pon-node --message-format=json
) > "$work/build.jsonl"
for stage in smoke control traced
do
    python3 -B "$d/run_scope.py" --reference "$V10B" --root "$COPY" \
        --cargo-json "$work/build.jsonl" --out "$work/$stage" --stage "$stage"
    python3 -B "$d/verify_scope.py" "$work/$stage" --stage "$stage"
done
python3 -B "$d/verify_scope.py" "$work" --pack "$work/data"
python3 -B "$d/analyze_walks.py" "$work/data"
python3 -B "$d/held_out.py" "$work/data"
```

The [verifier](verify_scope.py) reconstructs each original stdout from the prior native input and the compressed [observations](observations/). The trace stores counts, role labels and a successful comparison result through the process exit status. Ephemeral comparison streams and database contents are never published. Offline verification checks receipts and coverage, while native reruns repeat the byte comparisons. [The tests](test_scope.py) check the original source after removing the additions, 1,554 finite walk shapes, 5,456 SQLite comparisons with duplicate and empty ranges, and ten inconsistent measurement controls. These checks cannot attest to a host or qualify a production deployment.
