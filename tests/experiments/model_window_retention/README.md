# A confirmed V5 score does not measure retention

Three distinct successors to **the same released parent** earned the same 666,666 points and obtained native local confirmation. Their old-window results were 0/6, 6/6 and 6/6. The size of the signed update was identical. A consumer that needs the old behavior must check it separately.

These are small public conformance examples. Every row is exposed. The experiment measures deterministic fitting, release mechanics and retention of specific examples. It has no independent test set, private inputs, market demand, effect authority or production activation.

## Six fresh native histories

The [signed fixture](../../../formal/pon-nakamoto-v1/model_task_windows_oracle.py) supplies two six-row windows A and B. They activate at rounds 0 and 1 of a separately configured development network. We reproduce its exact manifest, features, reference training and owner pin. [The specification](../../../docs/development/specs/pon/MODEL_TASK_WINDOWS_V1.md) explains what this pre-genesis selection means. H denotes the separate historical 25 rows. Labels are defined by the fixtures. Some similar source snippets have different labels in A and B.

Each process executes 190 successive real Node blocks. The first 128 use the same parent-producing construction in every case. Legacy and AuthenticatedV1 exchange encoded packets in memory and compare full state at each height. The producer uses the original M06 helper functions pinned in [model_chain_replay](../model_chain_replay/README.md). No crate, protocol check or workspace profile changes. Both stores are dropped and reopened at heights 62 and 190 to check the exact current ILM3 model, release transaction and native confirmation. Each of three successor constructions runs with each backend as producer in a fresh pair of stores.

| Candidate | Training sequence | Visits | Mistakes during fit | H correct | A correct | B correct | Status |
|---|---|---:|---:|---:|---:|---:|---|
| Common parent | A | 72 | 6 | 6 | 6 | 0 | confirmed on A |
| new72 | B | 72 | 5 | 6 | 0 | 6 | confirmed on B |
| both72 | A then B | 72 | 32 | 7 | 6 | 6 | confirmed on B |
| all72 | H then A then B | 72 | 28 | 24 | 2 | 2 | offline comparison only |
| all185 | H then A then B | 185 | 41 | 25 | 6 | 6 | confirmed on B |

Each fit starts from zero, cycling through the indicated list. A mistake changes the predicted and correct class rows in opposite directions. We subtract row zero from all three rows. The first router always selects the second expert. The successor adds the difference between fitted and previous rows through a rank-two base operation. This makes its class scores equal to the new fit on every row. It retains the router and prior expert. The native reader compares all 7,758 bytes after reopening. Cross-window predictions are computed separately in Python on that exact model. They are outside the native release rule.

A visit evaluates one labeled row. Equal visits need not take equal CPU time. Fitting and plan serialization occur before the native clock starts. The **all185** arm consumes more visits and was selected after looking at these exposed examples. It supplies a capacity control only. The equal-budget all72 arm stops before completing the second pass and gets only 2/6 on B. That row is excluded from the native count.

On B the prior model gets zero, the best installed control gets two, and every native child gets six. The integer score is floor((6 − 2) × 1,000,000 / 6). All three transaction bodies use an operation of the same shape. This comparison controls for the number of blocks, transactions and packet sizes. Each history carries 9,412,968 encoded bytes over 190 packets. A second release becomes active at height 184, fails to meet confirmation at 189 and meets it at 190. The common first release and three later releases belong to three separate histories. None supplies finality or independent governance.

## A finite upper bound on repeated improvement

For a fixed panel with n rows and strongest fixed control correct on c, let p be correct answers by the actual parent. The [source rule](../../../trillionnium/crates/trnm-mvcc-fee/src/model_evidence_v3.rs) recomputes the parent, candidate and controls on the selected task material. Its score for q correct is

    floor(1,000,000 × max(0, q − max(p,c)) / n).

For 1 ≤ n ≤ 32 the score is positive exactly when q exceeds both p and c. The [release rule](../../../trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs) requires the parent to be current. On a single unreverted lineage of these V5 releases with fixed rows and controls, the next parent is that released candidate. The remaining potential n − max(p,c) is nonnegative and falls by at least one on each positive adoption. It bounds the number of future releases. In the abstract score graph, increases by one realize the bound. Concrete model updates, quorum outcomes and costs can only restrict it. An exhaustive dynamic program checks 12,528 triples (n,c,p). The upper bound does not apply across a change of panel, a rollback or a different release rule.

On H the installed controls get 18, 19, 19 and 19. Initial p is 3, so at most six positive releases are possible. The [actual fixed-panel history](../model_chain_replay/observations/history.json) moves to 24 and then 25, leaving at most one and then zero. The published 25/25 model gets 2/6 on A and 2/6 on B in this external comparison. A constant prediction of label 2 already gets 20/25 on H because the label counts are 3, 2 and 20. These counts further limit what can be inferred about progress.

Independently, the [public evaluation phase](../../../trillionnium/crates/trnm-mvcc-fee/src/public_evaluation.rs) closes intake at round offset 15 and opens adoption at offset 56. An adopted successor is unavailable as a parent during that round's intake. Under the original current-parent and single-head rules, at most one sequential step of that lineage can come from each 128-block submission round. The timestamp target is ten seconds per block, giving a nominal 1,280 seconds per round. This is a scheduling constraint, with no empirical assertion about block spacing. For the finite schedule of up to eight distinct pinned windows plus a possible historical prefix, sum a separate upper bound per constant-data interval. Use the actual parent performance on entry into each new interval, or zero for a conservative upper bound. Once the last task window stays fixed, extending the run alone cannot yield unbounded positive adoptions.

## Sensitivity to training order

For each panel order, keep that order fixed across passes. Use exactly 72 visits. Each of the six rows occurs six times per panel when both panels participate. A common permutation forces the order of examples in B to track A position by position. Independent permutations release that restriction. The numbers below are exhaustive counts on these particular examples, with no sampling distribution assumed.

| Rule | Order pairs | Current score positive | B perfect | Both perfect |
|---|---:|---:|---:|---:|
| Only B | 720 B orders | 720 | 720 | 0 |
| A followed by B, matched | 720 | 648 | 630 | 538 |
| One row of A then one of B, matched | 720 | 720 | 720 | 720 |
| A followed by B, independent | 518,400 | 480,360 | 464,236 | 410,584 |
| One row of A then one of B, independent | 518,400 | 484,244 | 400,564 | 326,168 |

The apparent ordering advantage reverses for perfect retention when dropping the matching constraint. Maximizing the count of positive scores would still favor alternating rows in this experiment. This gives different policy rankings for current improvement and retention. All permutation results are pure arithmetic. Only the table of six native histories above includes new actual releases.

For a correction on input x, every row z gains or loses exactly the inner product of x and z on the two changed logits. The enumerators maintain these scores using a precomputed Gram matrix. Starting at zero, this is the same linear update by induction. Subtracting class zero from each weight row at the end preserves the ordering and tie rule. Each inner product is bounded by 257 × 8². Even 72 corrections are within a signed 32-bit accumulator. Python checks 17 orders per rule directly in coordinates. The C++ diagonal is checked against all matched Python permutations.

## Reproduce

The recorded inputs use the public [development tree](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/984ab6ad177ad2cdf275f7890b427a0ae957b1a1) and [earlier helper](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/79f8af189b79398e19109e7c3dfc35777ff70210/tests/experiments/model_chain_replay). Keep those files together. For the offline checks use Python 3.11+ and the project's cryptography dependency. The observed Python environment used cryptography 50.0.0. The optional independent enumeration requires C++17, here GCC 14.2.0. Run at repository root.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/model_window_retention
python3 -B "$d"/verify.py
python3 -B "$d"/test_retention.py
python3 -B "$d"/verify.py --rebuild
```

[plan.py](plan.py) rebuilds the oracle and model bytes. [order.py](order.py) handles finite score bounds and matched permutations. [pairs.txt](pairs.txt) contains one nonzero cell per line, giving variant (0 concatenation, 1 alternation), A hits, B hits, independent count and its matched subset. Default readback checks the retained cells, pins, diagonal, measurements, parent links, reconstructed release references, wire sizes and cross-panel counts. The rebuild flag also compiles [independent.cpp](independent.cpp) in a new temporary directory and regenerates all cells. It does not launch the Node.

For fresh native execution use Linux, offline Cargo dependencies, the original lock and Rust 1.95.0. The recorded build supplied the same generated Python plan to the execute function in [native.py](native.py) in an isolated working directory with a warm target. Six disposable ledger pairs run serially. A new run may have different clocks and binary fingerprints.

```sh
w=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_TARGET_DIR="$w/target"
python3 -B "$d"/native.py --out "$w/records"
python3 -B "$d"/verify.py "$w/records"
```

[window.rs](window.rs) receives only fixture data. The compiler joins it to the pinned observation helpers in an isolated temporary directory. Reconstructing the original signed transactions and checking local native membership again requires a fresh run. No signing material, model authority, live chain checkpoint, private task source or consumer receipt is included.
