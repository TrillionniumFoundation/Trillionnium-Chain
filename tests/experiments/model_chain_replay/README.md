# Two confirmed V5 releases in a continuous development history

Two independent SQLite stores agreed on every active tip, generation and full state across 318 consecutive packets. They admitted the published joint router/expert update and its base/mask successor, observed each release meet the installed confirmation rule and read back the expected 7,758 model bytes after reopening. The third update had zero gain and could not publish. Four fresh processes repeated the **same history**, alternating the producer backend in ABBA order. This gives two distinct confirmed releases.

This exercise joins the [M06 controls](../../../trillionnium/crates/trnm-mvcc-fee/tests/model_evolution_v5.rs) to the real [Node](../../../trillionnium/crates/trnm-pon-node/src/store.rs). M06 tests can give the executor selected heights. The [original node example](../../../trillionnium/crates/trnm-pon-node/tests/evolution_cli.rs) shows admission of one candidate. Here the producer constructs every intervening block through native make, admit and activate_observed. Its peer decodes, admits and activates the encoded packet using the other backend. Transport is in memory in one process. Both use the same library on the same host.

## Findings

| Event | First | Second | Neutral |
| --- | ---: | ---: | ---: |
| Signed intake | 1 | 129 | 257 |
| Two commitments | 16 | 144 | 272 |
| Two reveals | 32 | 160 | 288 |
| Evaluation closes | 48 | 176 | 304 |
| Closure reaches confirmation policy | 54 | 182 | 310 |
| Publication requested | 56 | 184 | 312 |
| Release observed confirmed | 62 | 190 | none |
| Checked after reopening both stores | 62 | 190 | 318 |
| Parent / candidate correct on 25 public rows | 3 / 24 | 24 / 25 | 25 / 25 |
| Score | 200,000 | 40,000 | 0 |

For the two publications the observer checked depth and required work at inclusion, after five successors and after six. The deltas were 0, 10 and 12 against required work 12. Confirmation was false, false and true respectively. The active development pointer changed at inclusion. No finality or execution authority followed from that change or from the later confirmation. Both observers checked transaction membership, originating block and the closed evaluation. A fresh handle for each store rechecked the observations and full current model. The neutral transaction request at height 312 returned PUBLIC_EVAL_ADOPTION at construction. State stayed unchanged and an empty block filled that height. A third release identifier in the mathematical vector gives no third admitted release.

The only learning here is deterministic fitting on the exposed rows in the repository. Native PNW1 work used the configured legacy maintenance path. Neither solving that work nor observing the tag24 transaction measures generalization, external demand, distributed execution, compensation, independent data ownership or actual user adoption.

## Reproduction

Use [public inputs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/984ab6ad177ad2cdf275f7890b427a0ae957b1a1) plus this directory, on Linux with Python 3.11+, Rust 1.95.0 and an offline Cargo cache for the original lock. Run from the repository root. The first three commands suffice for readback and unit tests. Use a new output directory for the native run.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/model_chain_replay
python3 -B "$d"/verify.py
python3 -B "$d"/test_history.py
w=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_TARGET_DIR="$w/target"
python3 -B "$d"/run.py --out "$w/results"
python3 -B "$d"/verify.py "$w/results"
```

The captured execution called run.collect with the same arguments and order from a separate working directory using a warmed test target, on a shared host with reduced scheduling priority. It linked the original default Node library with its workspace test settings and the standalone observation code. The helper functions used to train, construct signed transactions, commit, reveal, compare witnesses and request releases come directly from the pinned M06 file. The public fixture keys have no operational use. No repository crate or configuration was edited. The new output argument checks internal consistency, including exact equality of history across replicas and trials. It allows clocks and binary fingerprints to vary between builds.

## Local cost and protocol time

Each timer starts after both stores open. It includes fitting and building candidates, block creation, two admissions, state comparisons, queries and three reopen pairs. The outer process clock in receipts.json includes startup and teardown. Stage timers in run-N.json give nanoseconds per height. The last column below covers work since the second activation through state readback and any closure, confirmation or reopening checks. Candidate construction, transaction preparation and some loop bookkeeping are outside the five stage timers. Rows are elapsed seconds rounded individually.

| Producer | Total | Make | Producer admit and activate | Encode, decode, re-encode | Peer admit and activate | Checks |
|---|---:|---:|---:|---:|---:|---:|
| Legacy | 95.996 | 2.891 | 35.563 | 0.009 | 54.038 | 3.475 |
| AuthenticatedV1 | 85.941 | 2.710 | 48.231 | 0.006 | 31.910 | 3.064 |
| AuthenticatedV1 | 91.880 | 2.990 | 52.026 | 0.006 | 33.478 | 3.352 |
| Legacy | 111.309 | 2.967 | 40.493 | 0.010 | 64.229 | 3.593 |

The two admission and activation stages took 93.06% to 94.08% of the inner elapsed time. This is serial work across two stores, including validation and persistence. Neither isolated disk time nor either owner's maximum independent service rate can be identified here.

The history has 307 empty blocks. A packet costs 318 header bytes, a two-byte transaction count, two bytes per transaction length, each signed transaction and a fixed 49,188-byte proof. Hence 318 × 49,508 + 17 × 2 + 7,989 = 15,751,567 encoded bytes. Of these, 15,641,784 (99.30%) belong to proofs. This is a low-occupancy history. Real framing, retransmission, gossip fan-out, payload availability and external evaluation are additional costs. Charging all this work to the model would also ignore unrelated transactions that could share a block.

The [frozen plan](../../../trillionnium/crates/trnm-mvcc-fee/src/public_evaluation.rs) permits candidate intake through offset 15 and adoption from 56. With ten-second timestamp steps and unchanged work, inclusion at offset 56 and confirmation at 62 cost 61 intervals from this fixture's intake at offset 1. Consecutive release confirmations are 128 intervals apart. These are synthetic timestamps. The timers above do not accelerate the protocol clock.

## Readback boundary

[history.json](observations/history.json) retains the common sequence of block IDs and lengths. Events list the inclusion height, transaction IDs and encoded lengths. Closure rows contain observation height, tip, confirmed prefix height, closure digest, closure block, confirmation and score. Release rows record observation height, tip, generation, depth, work delta, required delta and confirmation. Independent Python readback checks the ILF3 field offsets against the original vectors, active parent links, all sizes, event ordering, confirmation points, stage clocks and reconstructed native stdout digests for the four runs. It cannot independently recover discarded packets, databases or validate their signatures. A new native run is required to recheck those operations. Keep useful model outcomes per second unknown.
