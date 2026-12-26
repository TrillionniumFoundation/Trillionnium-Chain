# Atomic application checkpoints under a preserved prefix

**A bounded proposal read 2,560 prior rows per database instead of
14,080. Keeping the original full check increased end-to-end elapsed
time in all four pairs.** The median paired ratio for total elapsed
time was 1.0876. Current acceptance still depends on full verification.
The bounded result is a measured, conditional alternative for the
application boundary only.

The original [reader and native owners](../paired_reader_recovery/README.md)
are fixed at [861e14f7](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/861e14f7dc99cc4d98bb0cdf9355314190ccaa2e).
The same owner executable digest, eight linked libraries, 16 packets,
2,560 unique development transfers and all 11 ordered receipt prefix
digests were checked. Every admitted packet goes through the original
Legacy and AuthenticatedV1 owners. Every due batch is again checked
by both against the archive at depth six and work delta 12. These
observations have no finality or execution authority.

## Recovery contract

Four different positions matter. G is the joint verified journal
height. C is the latest application checkpoint. A is the journal ACK
height. D counts unique application rows. For this immutable history,
`N(h) = 256 max(0, h - 6)`. On clean handoffs,

~~~text
0 <= A <= C <= G <= A+1
G <= min(Legacy active height, AuthenticatedV1 active height)
D = N(C)
~~~

The first six heights have no due receipts. All give D zero. D cannot
stand in for C, and a matching height alone cannot establish content.

[checkpoint.py](checkpoint.py) prepares a local reference descriptor
per height in one pass over the complete native archive. The pass is
charged once per checkpoint trial. Each descriptor binds the genesis,
tip, height, batch length, cumulative count, batch checksum, previous
and current full prefix checksums. The input is the same ordered
canonical JSON used for the original application's delivery digest.
This requires a fixed reference. It does not produce authority for a
new branch or a live stream.

1. The reader retains the original joint commit of the verified step and
   full outbox. It requires identical owner replies and expected answers.
2. One SQLite application transaction checks the previous descriptor,
   count and prefix link. It writes each receipt, reads the complete
   ordered batch back and inserts its descriptor. Both become visible
   together. An empty batch also records a descriptor. A retry checks
   the complete record and all rows before returning an existing effect.
3. A separate journal transaction records ACK after application commit.
   Both files retain FULL synchronization and DELETE journal mode.
4. On reopen the candidate checks the journal and checkpoint frontiers,
   the descriptor at C and its predecessor, the last acknowledged step
   when pending, and the exact ordered outbox and application rows at
   each distinct nonzero height in {C,G}. It checks the expected source
   anchors and the batch checksum. It reads at most two batches in the
   outbox and one nonempty batch in the application. It **reuses** the
   recorded prefix checksum for earlier rows.
5. The original [full review](../paired_reader_recovery/coordinator.py)
   independently recomputes all saved bodies, counts and the delivery
   digest on the same databases on **every** start. Both views must
   agree before continuing. Final inspection reopens all stores, runs
   full review and compares every descriptor. No checkpoint alone
   authorizes delivery or skips native confirmation.

## Why the assumption matters

Assume exclusive ordered writers, fixed correct archive and descriptor
data, correct atomic local transactions, no rewind, and unchanged
earlier rows in both files. Start with fresh stores or an independently
verified complete prefix. A completed journal step extends a correct
prefix with one verified outbox batch. A rollback leaves C and D
unchanged. A successful application commit extends them with exactly
that batch and descriptor. A retry leaves the state unchanged. ACK
then catches up to C. Induction gives the invariants above. Since no
earlier record can change under these assumptions, equal boundary
bodies and metadata extend the previously verified prefix. This argument
relies on actual preservation, beyond simply retaining rows.

If each reopen must independently establish that every earlier row is
still equal to its reference with no trusted evidence of preservation,
it must inspect every such row. Reading just a boundary cannot establish
the current values of any unread rows. An in-file checksum does not
supply an independent preservation guarantee. With b newly due
receipts at each of m stops immediately after application commit, full
review therefore compares `b m(m+1)/2` earlier rows per file. The
candidate reads `b m` per file and uses an additional one-time
`b m` source pass. These are receipt-body counts. SQL indexes,
owner reopen, block-history checks, fixture index parsing, transaction
durability and final audit still have their own costs. The candidate
does not prove a linear bound on total system time.

## Paired measurements

[study.py](study.py) alternates the original reader and the new
[dual reader](reader.py) over four pairs of fresh local histories. Each
stops after application commit before ACK at every populated height
7 through 16. Every history produces 5,120 observations **per owner**,
including rechecks, 2,560 matching application retries and only 2,560
unique inserts. The two startup reviews alternate first position,
balanced two to two at each height. Timings include process launch
through exit and the checkpoint trial's separate reference preparation.
The identical native archive build, operator downtime, cleanup and
separate final inspection are excluded.

| Pair | Original total ms | Both reviews plus checkpoint ms | Added ms |
|---|---:|---:|---:|
| 1 | 1,481.770 | 1,514.711 | 32.941 |
| 2 | 1,447.847 | 1,578.283 | 130.436 |
| 3 | 1,432.162 | 1,564.104 | 131.942 |
| 4 | 1,496.925 | 1,624.374 | 127.450 |

Within the dual reader, accumulated full and bounded review times had
medians of 137.488 and 26.654 ms. The median paired full-to-bounded
ratio was 5.0438. Restricting to the first reviewer in each process,
the ratio of summed times was 4.1342. The candidate reduced historical
row reads by 81.82% in isolation. The measured dual reader still did
both sets of reads. Its setup took a median 23.839 ms, application
stage 48.478 ms versus 27.507 ms in controls and separate final audit
71.175 ms. These overlapping comparisons and medians cannot be added
to predict an unmeasured production speedup. No run delegated acceptance
to the bounded review alone.

## Transaction boundaries

A ninth native history exercises 13 additional planned stops. The
first two application stops explicitly roll back transactions. The
same boundaries repeat on the first two populated batches. The next
fresh processes read back the following positions.

| Last operation | G | C | A | D |
|---|---:|---:|---:|---:|
| Empty batch before descriptor, rollback | 1 | 0 | 0 | 0 |
| Empty batch after descriptor, rollback | 2 | 1 | 1 | 0 |
| Empty batch committed before ACK | 3 | 3 | 2 | 0 |
| First 256 rows written, rollback before descriptor | 7 | 6 | 6 | 0 |
| Descriptor and rows written, rollback before commit | 8 | 7 | 7 | 256 |
| Application commit before ACK | 9 | 9 | 8 | 768 |
| Journal alone committed | 10 | 9 | 9 | 768 |

The history also includes either owner alone, both owners before the
journal, and later application and journal stops. Full and candidate
views agreed through the final inspection. Across the nine histories
there were 93 planned stops. Normal transaction rollback and orderly
process restart were exercised. Power loss, storage faults, reorgs,
external payments and concurrent writers remain outside this experiment.

## Verify or reproduce

From the repository root with Python 3.11 or newer, run

~~~sh
bash scripts/project-preflight.sh
python3 -B tests/experiments/reader_checkpoint/test_checkpoint.py
python3 -B tests/experiments/reader_checkpoint/audit.py
~~~

[audit.py](audit.py) checks the retained native evidence against
the earlier oracle. For the oracle only, an explicit rollback maps to
the original journal-only stop. The raw stop label and the observed
application checkpoint are independently checked. Each appended
checkpoint vector stores startup C, bounded outbox and application row
counts, bounded and full nanoseconds, bounded-first flag and ending C.
[receipt.json](receipt.json) binds the exact concatenation of
[index.json](index.json), [paired.jsonl](paired.jsonl) and
[boundaries.json](boundaries.json), plus code and dependency digests.

To repeat on Linux using locked offline dependencies, run

~~~sh
RUSTUP_TOOLCHAIN=1.95.0 python3 -B tests/experiments/reader_checkpoint/repeat.py
~~~

The recorded run used the prior dependency artifacts read-only.
`--cached-deps` accepts a matching directory by digest. The default
build uses a fresh temporary Cargo target. Optional `--out` writes
a new JSONL file. Times vary. No production storage, rules or serving
processes are modified.
