# What three long native runs establish

The three named, normally ignored tests each passed once against the same
[immutable source](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/dfb969467ffb9bef9aa21f84b6130dc950de2489).
The runs used Rust 1.95.0, locked release mode, default features and one
test thread per binary. Pool and renewal overlapped. The [four local binary
digests](binaries.json) identify this observation only. A separate Python
reader subsequently walked all 5,926 packets, totaling 294,294,907 bytes
including 291,488,088 proof bytes. Empty and competing blocks count as
packet positions. The three streams are different workloads.

| Rust control | Packet positions | Transaction positions | Encoded bytes | Scope |
|---|---:|---:|---:|---|
| [Pool](../../../trillionnium/crates/trnm-pon-node/tests/local_mempool.rs) | 563 | 4,500 | 28,777,504 | One sender, one receiver, one reopen |
| [Renewal](../../../trillionnium/crates/trnm-pon-node/tests/task_lifecycle_v4.rs) | 1,010 | 3 | 50,006,647 | One command on three branches, two reopens |
| [Evaluation](../../../trillionnium/crates/trnm-pon-node/tests/evaluation_round_observation.rs) | 4,353 | 8 | 215,510,756 | Two candidates, one local round, one fork |

## Cost and time

For this 199-byte PNX1 transfer, each block carries 318 header bytes, two
count bytes, 49,188 proof bytes and 201 bytes per transfer including framing.
With n transfers and capacity b, filling all but the last batch requires
49,508 ceil(n/b) + 201 n bytes. Each block contributes the fixed cost once.
This identity describes packet framing. Actual admission, signature cost,
state updates, transaction dependencies and policy can limit b further.

In the [pool summary](pool.json) b was eight. The final batch held four.
Proofs were 96.23% of packet bytes. Total loop time was 18.342109 seconds,
or 245.34 admissions per elapsed second. This included local signing,
submission, snapshots, mining, activation, file recording and a reopen.
The subset timed from just before mining through packet write and checks
took 11.645803 seconds (63.49%). Its block median was 20.027 ms, nearest-rank
p95 was 30.739 ms and maximum was 35.189 ms. These are composite stages.
The implied rate across 5,630 logical seconds was 0.7993 transfers/s.
Neither clock measures steady public throughput. Retaining eight records
after 4,492 evictions does not bound database growth.

The [renewal](renew.json) took 13.198535 seconds on a frozen verifier clock.
The identical raw appeared at heights 900, 905 and 999 on competing branches.
The final height was 1,001. One local removal survived the switch and restart.
Requester next nonce was two and output count was zero. The test distinguishes
a local queue decision from a command's validity on another branch.

## What the consumer can observe

| Tip | Admitted phase | Confirmed round prefix | Phase at that prefix |
|---:|---|---:|---|
| 4,112 | Commit | 4,106 | Candidate |
| 4,128 | Reveal | 4,122 | Commit |
| 4,144 | Dispute | 4,138 | Reveal |
| 4,150 | Dispute | 4,144 | Dispute |
| 4,224 | Round ended | 4,218 | Adoption window |

The [archived observation](eval.json) matches the local CLI output. The
closed fixture score was ten. The separate candidate with missing reveals
aborted in Rust. At 4,144 the closure was visible. At 4,150 it met the
installed depth and work policy. The plan's adoption window starts at 4,152.
A heavier branch from 4,096 reached 4,225 and the Rust check rejected the
earlier view as stale. An integration must re-read the active reference
before use and independently authorize any effect. These observations confer
no execution, adoption, reward, governance or finality authority. No
independent model evaluation, training gain or ten-second service was measured.

## Reproduce

From a clean Linux checkout as an ordinary user, run
`bash scripts/experiments/native_lifecycle_v1/run.sh`. This creates a private
source export and builds the three original tests plus the CLI. Each test
runs separately in the reproduction. It records new digests and retains
the databases and raw packets in the printed directory. Times can vary.

For a small offline check, run `python3 -OB scripts/experiments/native_lifecycle_v1/analyze.py`
and `python3 -OB scripts/experiments/native_lifecycle_v1/test_analyze.py`.
These verify the pinned summaries and [per-stream inventory](packets.json).
For a full independent read pass the pool, renewal and evaluation output
directories to the analyzer in that order. The inventory hashes the ordered
packets prefixed by their little-endian u32 lengths. It checks framing, block
identifiers, ancestry within each stream, logged admission bytes, pool receipt
chain, renewal branch membership and evaluation snapshots. It does not
re-execute work, verify signatures or rebuild state. Only the small summaries
and reader are committed. The original packet stores stay outside Git.
