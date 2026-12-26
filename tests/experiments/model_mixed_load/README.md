# Sharing the first 190 V5 blocks with ordinary transfers

The two releases still confirmed at heights **62 and 190** when the 182
otherwise empty blocks each carried eight signed transfers. At height 190
both stores confirmed 1,408 of 1,456 transfers. Forty-eight had fewer than
six successors. The loaded branch added 292,656 encoded bytes, about 3.11%
of the control size. It created no extra model release.

## Experiment

The [prior history](../model_chain_replay/README.md) at
[79f8af18](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/79f8af189b79398e19109e7c3dfc35777ff70210/tests/experiments/model_chain_replay)
contains 318 blocks, 307 empty blocks, two confirmed releases and a third
neutral candidate. This comparison ends **before** the neutral round.
The control reproduces the original first 190 packet IDs and sizes, model
events, evaluation observations and release confirmations. Its denominator
is 182 empty blocks and 8 model-event blocks containing 12 transactions.

[mixed.py](mixed.py) generates an external caller from that pinned observer.
The original model helpers, development configuration, candidate fitting,
public rows, evaluation, packet construction, two-store readback and reopen
assertions remain intact for both published rounds. In each process a Legacy
and an AuthenticatedV1 store communicate by in-memory packet encoding, decoding
and re-encoding. They compare full states, current model bytes and tip after
each packet and reopen both stores at 62 and 190. The default-feature Node
library receives ordinary development transactions. No production settings,
real accounts, network peers or active build outputs are changed.

[mixed.rs](mixed.rs) requests 0, 1 or 8 signed transfers only at heights with
no original model transaction. Each transfers one test unit from development
account 3 to account 1. The caller uses the original public signing fixture
with consecutive sequences starting at the next sequence in the active state.
Account 3 is also the producer and the release sponsor. Its two signed release
transaction IDs change with the additional nonces. Both release identifiers,
all intake and evaluator transaction IDs, scores, closure digests, parents
and 7,758-byte model comparisons agree with the control. The loaded packets
and state histories differ. All repetitions of each load agree exactly.

At the end, each reopened store independently checks every transfer by ID and
originating block in batches of at most 64. The caller checks the observed
height, depth, required work 12, actual successor work, confirmation and
absence of finality and execution authority. The scheduled clock advances
ten seconds per height. At this horizon all transfers through height 184
qualify. Six later heights contain the unconfirmed tail.

## What the packets share

| Transfers per previously empty block | Included | Confirmed at 190 | Waiting | Packet bytes | Bytes per included transaction |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 | 9,412,968 | 784,414.00 |
| 1 | 182 | 176 | 6 | 9,449,550 | 48,709.02 |
| 8 | 1,456 | 1,408 | 48 | 9,705,624 | 6,611.46 |

The final column divides the entire history by 12 model transactions plus
the included transfers. Each packet already carries 318 header bytes, two
count bytes and a 49,188-byte proof. All three histories therefore carry
**9,345,720 proof bytes**. The model transactions add 6,424 signed bytes and
24 length bytes. Each transfer adds exactly 199 signed bytes and a two-byte
length. The total for load L is

    190 × 49,508 + 6,448 + 182 × L × 201.

The lower average reflects distributing a fixed cost over more transactions.
The marginal transfer still occupies 201 bytes. This experiment did not
fill blocks to a limit, combine a transfer with a model transaction in the
same block, or measure WAN framing, retransmission or saturation.

An independent check also compares three account fields at all 190 heights.
Let N(h) be transfers included by height h, zero before genesis. Relative to
the control, the recipient gains N(h) and the sender's sequence increases
by N(h). Its balance changes by −300 N(h) + 299 N(h − 20). The last term
comes from the producer's 20-block fee maturity. This cross-check separates
valid included transfers from the six-block confirmation decision.

## Publication cadence

The two observed confirmations span 128 logical intervals or 1,280 seconds.
Between them, 124 of the heights available to new transfers advance past
the six-successor boundary. This gives **0, 0.096875 and 0.775** newly
eligible transfers per logical second by the installed depth/work rule.
That interval calculation is derived from the calendar. Explicit transfer
queries ran only at 190. From genesis through 190 the measured confirmed
counts divided by 1,900 logical seconds instead give 0, 0.092632 and 0.741053.

For this stable branch and V5 profile the publication schedule has another
constraint. The [evaluation plan](../../../trillionnium/crates/trnm-mvcc-fee/src/public_evaluation.rs)
admits candidates only at offsets 0–15 in a 128-block round. The
[quorum rule](../../../trillionnium/crates/trnm-mvcc-fee/src/public_evaluation/quorum_v2.rs)
allows adoption from offset 56 after successful closure. The
[V5 derivation](../../../trillionnium/crates/trnm-mvcc-fee/src/model_evolution_v5.rs)
requires the active parent at intake. The
[executor](../../../trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs)
checks that parent again at publication, replaces the current reference and
cleans up prior-round or expired contributions. Once a release advances the
parent, another direct successor cannot have been admitted against the new
parent in the already closed intake window.

With at least six successors per confirmation, an upper count for this
single parent sequence at height h is max(0, 1 + floor((h − 62) / 128)).
It equals two at 190. At 318 the ceiling is three, but the original history
has only two because the neutral candidate did not qualify. This is an
upper bound under the stated profile. It carries no guarantee of a release.

The observed 128-height spacing also depends on **equal placement offsets**.
[phase.py](phase.py) enumerates calendar constraints using the 64-height
candidate lifetime. Intake s and publication t must have s ≤ 15 and
56 ≤ t ≤ s + 64. The first intake starts no earlier than 1. There are 255
placement pairs in round zero and 264 subsequently. The 67,320 combinations
for the first two rounds yield publication gaps of 105–151 heights before
other validity checks. These are necessary timing conditions only. They
are neither new native observations nor a minimum interval over arbitrary
confirmation delays.

## Measured cost on one host

Twelve fresh processes ran four matched triplets, with producer and load
orders Legacy 0/1/8, AuthenticatedV1 8/1/0, AuthenticatedV1 0/1/8 and
Legacy 8/1/0. The other backend always handled the peer. Each process
started two new stores. This balances the two endpoint treatments across
order and backend. The middle load always ran second. All runs shared one
host with other work and reduced scheduling priority.

The replay timer begins after both stores open and ends after the second
release check and reopen. It covers the original model work, signing,
making packets, two admissions and activations, encoding and decoding,
state comparisons and the scheduled model observations. Transfer queries
on both reopened stores run afterward. The outer process clock additionally
covers setup, output and teardown. Each table entry summarizes four trials.
Medians of separate columns need not add to the median process time.

| Load | Replay seconds, min / median / max | Median final transfer queries, s | Median confirmed transfers per process second | Two admission stages / replay time |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 27.679 / 33.412 / 40.353 | 0.000 | 0 | 91.42% |
| 1 | 28.599 / 35.471 / 44.409 | 0.041 | 4.94 | 91.08% |
| 8 | 33.787 / 36.115 / 42.087 | 0.314 | 38.61 | 90.94% |

The fourth column divides each process's confirmed transfer count by its
own wall time before taking the median. It measures accelerated local
replay. The last column pools both stores' admission and activation time
over the sum of the four replay clocks. It includes validation, persistence
and scheduling delays. Isolated CPU, disk and network costs are unknown.

For load eight the four replay differences against each triplet's
zero-load control were +6.894, −6.566, +6.595 and +6.326 seconds in trial
order. Their mixed signs and overlapping ranges do not support a precise
incremental time cost per transaction. The encoded byte increment is exact
for this format. A next experiment can split validation from commit time
on a controlled host, while retaining both release checks and the transfer
tail. Improving ordinary occupancy helps amortize packet bytes. Increasing
the number of parent-linked releases additionally requires evidence on
candidate windows, evaluation dependencies and successful training.

The [summary](summary.json) gives each run and paired difference. The five
stage columns are make, producer admission and activation, encode/decode,
peer admission and activation, and checks. Signing time for the added
transfers is measured separately. The last stage includes model checks,
reopens and bookkeeping. Stage sums exclude some preparation and loop time.

## Reproduce and inspect

Use Python 3.11 or newer at the repository root. Keep the preceding
[model history](../model_chain_replay/README.md) available.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/model_mixed_load
python3 -B "$d"/verify.py | cmp - "$d"/summary.json
python3 -B "$d"/test_mixed.py -v
```

[verify.py](verify.py) invokes the prior checker and verifies the new
observations against the same vector. The [receipts](observations/receipts.json)
pin the generated caller, original helper digest, linked libraries, compiler
and stdout digest per process. Each load retains one block history and all
ordinary transaction IDs in chunks of at most 512. Each trial stores its
own clock samples. The checker reconstructs every original stdout byte,
checks the account differences, byte formulas, quorum closures, release
observations and timing bounds. Packet signatures and full database contents
are checked only in a native run. The offline records contain no key material.

For a fresh run on Linux with Rust 1.95.0 and a locked offline dependency
cache, choose a new folder. The default build creates an isolated Cargo
target. The retained run used the optional `--exact-prior-deps` mode pointing
to a read-only set of previously built libraries. All seven selected rlibs
matched the upstream artifact digests before and after linking. No active
Cargo target was written. Rebuild paths and clocks can change the resulting
digests and times.

```sh
work=$(mktemp -d)
RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true python3 -B "$d"/mixed.py --out "$work"/data
python3 -B "$d"/verify.py "$work"/data
```

The two models were fitted deterministically to the same exposed test rows.
The experiments give two distinct release identities across three local
histories. No finality, production capacity, independent learning quality,
training reward, distributed adoption or useful updates per second follows.
