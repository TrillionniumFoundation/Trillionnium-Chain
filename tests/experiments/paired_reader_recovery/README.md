# Resume a parallel two-ledger reader after planned stops

Four paired local trials delivered the same **2,560 distinct development
transfer observations** with and without five planned stops. Across all
13 histories, 100 stops and 13 final reopens, neither owner applied any
height twice. Every run ended with the same ordered receipt bodies. The
median within-pair elapsed ratio with five stops was **1.6723**. The
reader can recover from these specific gaps between commits. It still
has to pay for process restarts, repeated checks and persistence.

This extends the [per-height comparison](../paired_receiver_barrier/README.md).
An application that already requires both stores should track verified
progress separately from the active tip of either store. The comparison
uses public development fixtures at [3fd1a06d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/3fd1a06df925860154e1f98be2e4978ecce364ae)
and the same pinned default-feature Node library as the prior experiment.
All data and clocks are local to this replay.

## Contract

[owner.rs](owner.rs) builds 16 fixed packets with the prior public
generator, ten blocks of 256 transfers followed by six empty blocks.
Their IDs and sizes match the [earlier archive](../history_prefetch/trace-256.json).
Each owner runs in a separate process and directory. One uses Legacy
and one uses AuthenticatedV1. At each height the reader dispatches to
both, with a single outstanding height. The two one-sided stop cases
send only the named owner its last request. No future height is issued
until both replies, the joint journal, application delivery and its
acknowledgement are complete.

New packets use the original [Node methods](../../../trillionnium/crates/trnm-pon-node/src/store.rs)
`admit` and `activate_observed`. A restarted owner already at the
requested tip checks its stored packet and observed history again.
Both paths check tip, active state, generation and stored bytes against
the archive. From height 7 each calls `confirmations` on the 256
transactions included six heights earlier. The owner compares the
full response and checks each transaction, inclusion and observation
anchor, depth six, work delta 12, required work 12 and status. Every
observation is confirmed with no finality or execution authority.
This uses the development observation clock at genesis time plus ten
seconds per height. No current network time is inferred.

[coordinator.py](coordinator.py) compares both complete ordered replies
with each other and the fixed archive. One SQLite transaction then
records the joint step and its full outbox. A **separate SQLite file**
represents the entire application effect. One local transaction records
the full ordered batch, keyed by transaction and by height plus position.
An existing batch must match every field before reuse. A subsequent
transaction on the first file acknowledges it. Both files use DELETE
journal mode and FULL synchronization. There is no cross-file commit.

On each start the reader opens both owners, checks their active states,
and reconstructs the journal and application prefixes from disk. It
checks every saved row against the fixed source observations, including
any unacknowledged batch. It requests both owners' evidence again at the
next unacknowledged height. Reopening earlier acknowledged entries uses
archived evidence under the fixed-history assumption. The final
`inspect` reopens both owners and checks all stored receipts again
without dispatching another packet.

## Progress and observed boundaries

Let L and R be the two active heights, G the journaled joint height, A
the acknowledged height and D the unique application row count. Write
`N(h) = 256 max(0, h - 6)` for this 16-height history. The five stops
in each interrupted paired run gave the following durable states,
independently read back by the next processes.

| Last completed action | L | R | G | A | D |
|---|---:|---:|---:|---:|---:|
| Legacy alone at 7 | 7 | 6 | 6 | 6 | 0 |
| AuthenticatedV1 alone at 8 | 7 | 8 | 7 | 7 | 256 |
| Both at 10 before joint commit | 10 | 10 | 9 | 9 | 768 |
| Joint commit at 13 before delivery | 13 | 13 | 13 | 12 | 1,536 |
| Application commit at 16 before ACK | 16 | 16 | 16 | 15 | 2,560 |
| Final open | 16 | 16 | 16 | 16 | 2,560 |

Inductively, before requesting h both ledgers have either h-1 or h.
A single new completion changes only that owner's position. A matched
pair permits G to advance to h, preserving `A <= G <= A+1` and
`G <= min(L,R)`. While A lags, both ledger heights must equal G.
The atomic application batch leaves D in `{N(A),N(G)}`. ACK can
advance only after checking that effect. The unique transaction and
position constraints plus full equality on retries prevent counting a
row twice. On the last retry all 256 rows already existed and none were
inserted. Under the fixed history, single reader, successful operations
and finitely many stops, each uninterrupted step increases A by one.
A failed check halts further progress.

## Measured cumulative cost

[The supervisor](campaign.py) alternates the first arm over four pairs
on fresh stores. It measures subprocess launch through exit, summed
over all sessions until the last ACK. The archive, build, final audit,
directory cleanup and any operator downtime are excluded.

| Per history | Clean | Five stops |
|---|---:|---:|
| Median wall time, ms | 620.942 | 1,081.306 |
| Median child CPU, ms | 855.418 | 1,240.979 |
| Median separate final audit, ms | 71.250 | 75.624 |
| Native receipt observations per owner | 2,560 | 3,584 |
| Prior journal bodies reread at startup | 0 | 5,376 |
| Prior application bodies reread at startup | 0 | 5,120 |
| Unique application receipts | 2,560 | 2,560 |

The four elapsed differences were 380.165, 550.046, 406.006 and
456.311 ms. Mean added wall time was 448.132 ms. Its disjoint mean
components were 83.093 ms to open, 53.020 to review prior progress,
83.975 for owner dispatch and response checks, -0.914 for journal work,
4.835 for the application, 11.236 for ACK, 16.109 to shut down and
196.777 outside the timed reader body. The residual includes Python
startup, imports, reporting and exit. It cannot be assigned entirely to
the database. The small negative journal difference reflects variation.
Child CPU uses Linux cumulative waited-child resource accounting and
can exceed elapsed time with concurrent owners.

A further five native histories stopped at **each** of the 16 heights,
one history per stop type. The 80 additional cuts include heights with
zero due receipts. All ended with identical output. Total elapsed times
in the table order above, excluding the final open, were 1,994.927,
2,105.512, 1,716.365, 1,814.583 and 1,729.979 ms. These are individual
observations with different amounts of overlapping work.

Startup review scales with the sum of prior prefix sizes. At restart i
the reader rechecks N(G_i) journal bodies and D_i application bodies.
For b receipts per populated height and m populated due heights,
stopping before joint progress at every height costs
`b m(m-1)/2` prior bodies per file. Stopping after application commit
costs `b m(m+1)/2` per file. Here that is 11,520 or 14,080, even
though only 2,560 rows are ultimately delivered. Repeated full-prefix
review is quadratic under this restart pattern. A longer-lived reader
or fewer planned restarts could reduce cost without changing replay
checks. Any incremental checkpoint design still needs an independent
argument for validating the older prefix.

## Reproduction and limits

From the repository root with Python 3.11 or newer, run

~~~sh
bash scripts/project-preflight.sh
python3 -B tests/experiments/paired_reader_recovery/test_recovery.py
python3 -B tests/experiments/paired_reader_recovery/verify.py
~~~

[verify.py](verify.py) derives events and frontiers from the scheduled
cuts and checks the ordered body digests at all 11 receipt counts. The
unit tests also enumerate 7,776 abstract combinations at the five chosen
heights. Those combinations are algebraic checks only. [receipt.json](receipt.json)
binds the compiler, original dependency artifacts, helper sources,
Python drivers and the concatenated output of [index.json](index.json),
[pairs.jsonl](pairs.jsonl) and [every-height.jsonl](every-height.jsonl).
The retained data provide checksums and counts. To re-execute each
native comparison with full data on Linux, run

~~~sh
RUSTUP_TOOLCHAIN=1.95.0 python3 -B tests/experiments/paired_reader_recovery/launch.py
~~~

The recorded run used the prior read-only dependency cache. The launcher
accepts the matching directory via `--cached-deps` or builds offline
from locked dependencies in an isolated temporary target. Optional
`--out` writes a new JSONL file. Timings vary. Each session records
start and end vectors [L,R,G,A,D], the startup delivery digest, elapsed
and CPU nanoseconds, stage times and events. An event stores height,
checked-owner mask, newly applied mask, new journal step, inserted rows,
existing matching rows and ACK. Legacy uses bit one and AuthenticatedV1
bit two.

These are orderly stops between successful operations on an immutable
direct branch. The fixture equates generation and height only there.
No power loss, interrupted transaction, competing branch, parallel
reader, external payment, irreversible side effect or network service
was tested. An outside application would need an independently durable
idempotent effect or a reconciliation protocol. Individual ledgers can
be ahead of the reader. These observations cannot establish production
throughput, irreversible consensus, training progress or exactly-once
delivery to an arbitrary external system.
