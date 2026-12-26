# V10b parent binding and successor commitment cost

**Retaining an exact parent snapshot reduced checked execution time in 128 of 128 paired calls.** The median factor ranged from 1.74 to 10.58 across the eight workloads, compared with rebuilding a parent tree for each call. This includes checking every actual parent value. It assumes a snapshot already exists. Charging the measured one-time cost of creating it changed the single-call result to 64 faster cases in 128.

Successor cost depends on the fraction of the state that changed. With 514 parent keys and 514 changes, the checked incremental successor took 14.18 ms, compared with 12.74 ms for full recomputation including a change list. With 2,050 parent keys and exactly the same signed transactions, the corresponding medians were 13.46 and 46.79 ms. A fixed strategy selected by transaction count alone would miss this difference.

## Scope and inputs

This experiment uses the unmodified public M06 library at [V10b 7f00287d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). The stored [build receipt](observations/receipt.json) matches the [earlier scaling study](../v10b_executor_scaling/README.md) on the Cargo artifact stream, five linked library digests, compiler, profile and original fixture helper bytes. [Input pins](pins.json) include the prior transaction, receipt, parent and successor identifiers. A repeat build may have different build digests and times.

Every call uses 256 ordinary signed development transfers, eight workers, the installed configuration, height one, a common miner and a common parent block identifier. Each existing account has a billion units and starts with nonce zero. The two parent sizes have 512 or 2,048 funded accounts plus two metadata keys. The larger parent adds 1,536 idle accounts and adjusts issuance accordingly. Within each size all four workloads use **the same parent** and vary the distribution of senders and recipients. The prior study's two 514-key cases with 256 senders also match exactly on successor roots.

Shared workloads have 2, 64 or 256 senders and one destination. The distinct workload has 256 senders and 256 destinations. All recipients already exist and differ from senders. Changes comprise the debits, credits, issuance update and one new reward. Accordingly 514 changes means 513 updated keys plus one insertion. Both sizes have the same signed inputs and ordered receipts for a given routing pattern. Parent payloads are 53,350 and 213,095 canonical key and value bytes.

## Four paths

1. **Direct** uses [pon_executor::execute](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs#L2919) as in the scaling study. The call computes the complete successor root. There is no checked parent binding or returned delta in its interface.
2. **Full** uses [CheckedExecutionParent::check_and_bind](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_commitment.rs#L1014) and then its original executor. The optional snapshot budget has zero keys, the control used in [upstream tests](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_commitment/full_root_arithmetic_tests.rs#L121). This selects the complete original computation without an arithmetic cache and produces the complete change list. Both observations must say `FullRoot(KeyBudget)`. Protocol input limits, transactions and validation stay fixed. This is a controlled fallback, with no claim that these inputs exceed a default cache limit.
3. **Cold** uses [check_and_bind_with_arithmetic](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_commitment.rs#L1032) with default cache limits and no prior. The parent reports `RebuiltTree`, the successor `CheckedApply`.
4. **Prior** uses the same default entry point with the exact opaque result of [checked_snapshot](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_commitment.rs#L750) for that parent. Every call binds the actual immutable parent again and checks its expected root. Both observations report `CheckedApply`. The parent has an empty delta. The successor has all real changes.

The last two paths are the comparable default pair. This entry point is present in the candidate [Node store](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L3508). The fixture supplies the actual parent and recomputed expected root in memory. It does not exercise the Node's authoritative SQL read, cache lookup or branch selection. Full additionally changes the cache budget, snapshot output and arithmetic option. Direct provides a reference for work inside the standalone executor. Its apparent wall-time ratio cannot replace a comparison between checked calls.

## Measured calls

Each cell is a median elapsed time in ms. Wall runs from dispatch through binding, execution and release of the binding, excluding caller-side verification and destruction of returned outputs. The paired factor is the median of the 16 individual cold wall times divided by their matching prior wall times. It need not equal the ratio of the two medians.

| Parent keys | Senders and destinations | Changed keys | Direct wall | Full wall | Cold wall | Prior wall | Cold / prior |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 514 | 2 shared | 5 | 14.02 | 25.31 | 13.93 | 2.93 | 4.66 |
| 514 | 64 shared | 67 | 14.48 | 26.22 | 15.37 | 4.52 | 3.53 |
| 514 | 256 shared | 259 | 14.25 | 26.47 | 20.10 | 8.97 | 2.27 |
| 514 | 256 distinct | 514 | 15.67 | 29.01 | 29.64 | 18.08 | 1.74 |
| 2,050 | 2 shared | 5 | 50.03 | 100.70 | 49.42 | 4.97 | 10.58 |
| 2,050 | 64 shared | 67 | 51.10 | 98.89 | 52.37 | 6.09 | 8.32 |
| 2,050 | 256 shared | 259 | 51.31 | 98.88 | 57.83 | 10.58 | 5.36 |
| 2,050 | 256 distinct | 514 | 50.90 | 98.20 | 62.55 | 18.43 | 3.47 |

The native [state_root_ns](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs#L3418) surrounds the successor commitment callback. In the checked paths this includes preparing the delta and, when available, the successor snapshot. It measures more than arithmetic. Parent checking is timed separately. The executor's transition timer excludes some block work, so these columns do not sum to wall time.

| Keys | Changed | Cold parent | Prior parent | Direct root | Full stage | Cold stage | Prior stage | Prior stage faster than full |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 514 | 5 | 10.92 | 0.10 | 11.18 | 11.41 | 0.30 | 0.29 | 16/16 |
| 514 | 67 | 11.12 | 0.09 | 11.66 | 11.69 | 1.76 | 1.81 | 16/16 |
| 514 | 259 | 11.09 | 0.09 | 11.59 | 11.70 | 6.11 | 6.17 | 16/16 |
| 514 | 514 | 11.80 | 0.15 | 12.35 | 12.74 | 14.34 | 14.18 | 2/16 |
| 2,050 | 5 | 44.47 | 0.62 | 46.41 | 47.11 | 0.70 | 0.89 | 16/16 |
| 2,050 | 67 | 45.70 | 0.60 | 47.03 | 46.99 | 2.49 | 2.41 | 16/16 |
| 2,050 | 259 | 45.54 | 0.60 | 47.83 | 46.21 | 7.59 | 6.77 | 16/16 |
| 2,050 | 514 | 44.46 | 0.63 | 46.16 | 46.79 | 13.11 | 13.46 | 16/16 |

Parent binding accounts for much of the observed cold cost. Reuse still requires a full comparison of actual bytes. The dense smaller case shows why the stages matter. Checked apply loses to the full successor stage in 14 of 16 rounds, while the complete prior call beats the full call in all 16. The full path must also rebuild the parent root and supplies no retained successor. Switching strategies purely on the successor timings could increase future costs. The measurements establish no universal switch point.

## When does preparing a snapshot pay for itself?

[reuse.py](reuse.py) charges the measured parent seeding time S once per process and cohort. For any selected set of its measured repetitions, write C for cold wall and P for prior wall in each pair. The computed saving is the sum of C − P over those pairs, less S. Any additional retention, eviction or lookup cost must fit inside that saving for the same comparison to stay favorable. This is an accounting scenario over matched calls. No cache lifetime policy was installed or timed.

| Uses of this fixed parent | Faster with seed on the first k rounds | Faster over every k-element subset | Minimum saving, ms |
| ---: | ---: | ---: | ---: |
| 1 | 13/32 | 64/128 | −10.72 |
| 2 | 32/32 | 192/192 | 7.10 |
| 3 | 32/32 | 128/128 | 19.53 |
| 4 | 32/32 | 32/32 | 31.03 |

Each process contributes four paired rounds per cohort. Subsets overlap and share a seed measurement. The 192 two-call comparisons are the 32 process/cohort groups times six selections. These are finite checks, with no statistical independence claim. The snapshot software charge for one retained parent is 1,002,832 or 3,976,528 bytes. This excludes the input State, other snapshots, executor allocations and store memory. The observed charge is unsuitable as a process RSS estimate.

## Evidence and reproduction

The [caller](observer.rs) obtains a one-worker native reference for each input, checks a separate balance, nonce, fee, subsidy and reward calculation and recomputes the complete resulting root. Every timed call must agree on every state value, the root and every ordered receipt byte. Each checked call also matches its entire ordered list of changed keys, old bytes and new bytes against a separate state comparison. All 256 signatures and commits are required for every call. The external caller retains its assertions in the optimized build. The public logs preserve identities and timing counters. A fresh native execution is required to recheck the full values.

Four Linux processes each execute eight cohorts in rotated order. A cohort has one excluded warm-up and four measured rounds, each using all four paths in a balanced order. The evidence covers 640 timed invocations, including 128 warm-ups. Clocks may reflect other work on a shared host. [summary.json](summary.json) retains per-process ratios and [reuse.json](reuse.json) retains the paired cost calculations. The raw sample columns are round, arm (direct 0 through prior 3), wall, binding, transition and commitment nanoseconds, signature verifications, speculative count, direct commits, reexecutions and optional observation. The observation contains the two reported methods, two workspace charges, optional retained successor charge, changed keys and changed payload bytes.

Use Python 3.11+ with this directory and its sibling scaling study for the retained checks.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/v10b_state_root_cost
python3 -B "$d"/test_cost.py
python3 -B "$d"/verify.py | cmp - "$d"/summary.json
python3 -B "$d"/reuse.py | cmp - "$d"/reuse.json
```

For a new run, point V10B at the exact candidate checkout and use Rust 1.95.0 with its locked offline dependencies. Retain the original successful Cargo JSON stream to reuse an existing build, or generate one as below. The runner builds only the external caller in a temporary directory. Use a fresh output directory each time.

```sh
set -eu
d="$PWD/tests/experiments/v10b_state_root_cost"
work=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2
(cd "$V10B" && bash scripts/project-preflight.sh --audit)
(cd "$V10B/trillionnium" && cargo build --release --locked --offline --lib \
  -p trnm-mvcc-fee --message-format=json) > "$work/cargo.jsonl"
python3 -B "$d"/run.py --root "$V10B" --cargo-json "$work/cargo.jsonl" --out "$work/data"
python3 -B "$d"/verify.py "$work/data"
python3 -B "$d"/reuse.py "$work/data"
```

The next owner-level comparison should count actual eligible prior hits, cold rebuilds, invalidations and fallback reasons across distinct consecutive parents. Charge the complete store operation including durable admission and rechecks. Repeating the same development preview cannot establish distinct accepted blocks, recovery behavior, Node throughput, model improvement or external use.
