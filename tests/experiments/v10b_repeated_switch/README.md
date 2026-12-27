# Five clean owner changes during one live delivery stream

**Two of eight trials met startup and all 80 scheduled delivery deadlines
at six seconds. Only one of those two also fit the one-second binding
assumption.** It covered only 76 of the 80 live per-release due instants
when represented as six successive owner generations. Activation remains
HOLD_NO_GO.

The [preceding experiment](../v10b_retained_stream/) retained an existing
store through block 120, checked it on opening, caught up to 128, then
received 80 more blocks. This test extends that caller to five handovers at
135, 151, 167, 183 and 199. Ten blocks in each group of 16 contain 256
signed transfers, for 12,800 during the live interval. The producer stays
active. Each handover writes and syncs a checkpoint, renames it, syncs its
directory, clears in-memory completed and pending records, drops the reader,
reopens the store and checks the answers. Each child also reopens both stores
after the run and compares the full history. These are service changes
inside one test process with independent stores, local clocks and a tmpfs.
There is no physical durability or separate operator claim.

## Scope of the two comparisons

* Full checkpoints include all live query groups so far, numbering
  7, 17, 27, 37 and 47. The producer supplies the corresponding comparison
  answers on that step. This intentionally charges additional producer work.
* Window checkpoints keep one confirmed group and six pending groups,
  together with the digest of all completed transaction IDs. The receiver
  reconstructs older groups from its own packets on reopen. A retained test
  archive supplies the identifiers and byte comparison, so this test does
  not establish autonomous discovery or bounded recovery work. The seven
  saved groups have the same statuses as the last seven of the full
  checkpoint. Completed-set digests and all original final answers agree.

Checkpoint payloads total 77,879,308 versus 20,189,005 bytes. The second
also rereads 13,066,880 encoded historical packet bytes. Neither count
represents physical disk operations. The comparisons combine serialization,
additional producer confirmation queries, reconstruction and contention.
Do not attribute the elapsed difference to the write size alone.

## Chronological observations

Values are seconds except counts. The producer binding interval starts after
transaction construction. The scheduled clock starts from the original
request after a single ten-second lead and includes upstream lateness. The
handover column sums all five save, close, reopen and recheck intervals.
CPU is for the entire child. A miss means completion later than the scheduled
time plus six seconds.

| Trial | Keep | Period | Binding max | Switch sum | Scheduled max | Misses | CPU |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0 | window | 1 | 0.602 | 6.981 | 3.306 | 0 | 46.562 |
| 1 | full | 1 | 3.196 | 16.585 | 14.192 | 26 | 49.333 |
| 2 | full | 0.25 | 3.593 | 17.290 | 71.244 | 74 | 52.421 |
| 3 | window | 0.25 | 1.298 | 6.684 | 58.643 | 74 | 46.860 |
| 4 | window | 0.25 | 1.197 | 6.710 | 59.151 | 74 | 48.015 |
| 5 | full | 0.25 | 4.606 | 19.699 | 85.930 | 75 | 56.449 |
| 6 | full | 1 | 3.399 | 16.334 | 14.211 | 26 | 48.940 |
| 7 | window | 1 | 1.007 | 7.102 | 4.806 | 0 | 47.604 |

Trial 7 reached 1,006,998,583 ns for one binding. Seven trials therefore
have no participation projection. Trial 0 is projected under 6 and 8 seconds
with a continuous owner, then with explicit gaps. A continuous owner is
present at all 80 per-release due instants. With gaps the reader is present
at 76, with zero and one absent paced floor respectively. An original rule
can hold while the reader is absent. Additional assumed time after measured
completion, if any, is recorded in each projection. Computed cuts, declared
qualification, coverage and scheduled delivery have separate tests.

## Reproduction

Each of two small pilots and eight main runs used a fresh transient Linux
user service at a 25% CPU limit, 2 GiB, zero swap and nice 10. The shared
host had other work. After turn 4 the launcher stopped at a free-space
precheck before creating turn 5. For the last three runs the output logs
moved to tmpfs, preserving the original executable, scheduling order, service
settings and tmpfs state location. The existing five and two pilots were
retained. Timing and log storage differ. The reproduction launcher assumes
sufficient space for one uninterrupted series.

    python3 -B test_repeated.py
    python3 -B receipt_steps.py observations
    python3 -B successive.py --source "$V" | cmp - membership.json

The first two commands use the archived observations and sibling experiments.
The last also runs the original finite participation checker at the pinned
V10b source. To repeat on a suitably provisioned host, use the same release
checkout of the source and the pinned development library stream from the
earlier history experiments. New clocks are separate observations.

    python3 -B repeat.py "$V" "$STREAM" "$RUN"
    python3 -B receipt_steps.py --archive "$RUN" "$RECORDS"
    python3 -B successive.py --folder "$RECORDS" --source "$V"
