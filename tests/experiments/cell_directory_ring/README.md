# Finding a release through a partitioned directory

After directory 0 closed, two extra copies kept all six versions readable
through the planned departure of directory 1. Protecting against any
single next departure required three copies. Omitting repair before the
same two adjacent departures left all three original data providers up,
but no entry could return a complete origin list. The reader deferred
even its previously loaded version 4 because this application requires a
fresh complete directory view.

These are real loopback TCP transfers among separate local Python
processes. Readers can enter through any active slot. A trusted
controller still provisions membership, announces version records and
coordinates normal exits. It uses no public discovery, production
authority, independent operators or native protocol modification.

## Reproduce

Use Linux, Python 3.10+ and the standard library. Keep the sibling
directories [cell_directory_discovery](../cell_directory_discovery/),
[cell_matrix_site_directory](../cell_matrix_site_directory/) and
[cell_matrix_weight_profiles](../cell_matrix_weight_profiles/).
The first command uses existing receipts without opening sockets.
A complete run needs a fresh result directory and a small temporary
area. All listeners bind only to 127.0.0.1 with ephemeral ports.

```sh
python3 -B verify.py
work=$(mktemp -d /dev/shm/cell-ring.XXXXXXXX)
nice -n 10 python3 -B exercise.py "$work/receipts"
python3 -B verify.py --records "$work/receipts"
```

The output shows exchange counts and application bytes for setup,
the ten ordinary discovery calls including internal transfers, and
the separate entry checks. Receipts in `records/` use the four-second
lease duration of the earlier experiment. The ring's placement lease
starts before reading the six maps and never refreshes during a run.
A late reader fails the experiment. Use a host with enough CPU time
to perform one schedule within this interval. `--kind normal32
--case repair` limits the producer to one case.

## Partition and lookup

The unchanged three provider processes use the fully provisioned
site layout from the earlier file experiment. Every site holds one
encoded lane per origin, the six maps and one 56-byte inventory.
The directory controller obtains the three inventories and reads
six maps from site 0. It extracts the actual origins of each view
from its MGS2 runs. Each generation g gets a **43-byte record**
containing g, a dependency mask, three geometry bytes, a common
eight-byte deadline and three ten-byte site entries. Each site
entry includes its port and only its eight-byte row for g.

The initial primary is (g − 2) modulo four. It forwards one copy
to its clockwise successor. The controller supplies only the active
slot mask, membership epoch and next-hop port to each directory.
Each directory holds a strict subset of the six records in memory. The table shows the actual placement.

| Slot | Initial versions | After slot 0 exits and full repair |
|---|---|---|
| 0 | 2, 5, 6 | closed |
| 1 | 2, 3, 6, 7 | 2, 3, 5, 6, 7 |
| 2 | 3, 4, 7 | 2, 3, 4, 6, 7 |
| 3 | 4, 5 | 4, 5 |

A reader knows the collection, desired generation and one current
entry address. The entry resolves the target locally or forwards
clockwise until the first copy or one complete circuit. It resolves
each other required origin the same way. It combines those rows into
the earlier V reply, marking unrelated roles absent. The original
reader's map expansion, range collection, parity decoding and
checkpoint routines run on that reply. An incomplete directory
returns zero offers before any map or lane request. Queries are
serialized. Membership changes happen between requests with no
in-flight transfers.

The F32 and F16 near-normal layouts both resolve 7 through origins
2, 3, 4, 5 and 7. The repeating 16 KiB fixture uses 2, 3, 5 and 7.
Every version requires origin 2. Site and payload identity are fixed
throughout. Two site lanes suffice, so each successful reader uses
the first two eligible providers.

## Maintenance and recovery

Four directory slots start. All six targets are queried independently
at **every current entry** in every phase. Full reads always enter
through slot 3. A reader loads 4, writes a checkpoint and exits.
After 0 closes a second reader reopens it, checks 5 and writes the
next checkpoint. After the second departure a third reader tries
7 then 4 using that state, followed by six independent cold loads.
A separate unmodified single directory runs the same ten requests
while online. It then exits before ring use. No client dials an
address that has exited.

| Schedule | Second exit | Additional records copied | Final targets found at each entry | Complete reads out of ten |
|---|---:|---:|---:|---:|
| Adjacent | 1 | 0 | 0 / 6 | 2 |
| Targeted | 1 | 2 | 6 / 6 | 10 |
| Repair | 1 | 3 | 6 / 6 | 10 |
| Opposite | 2 | 0 | 6 / 6 | 10 |

Slot 0's exit leaves only one copy of 2 and 6 on slot 1, and one
copy of 5 on slot 3. For the planned exit of 1, transfer 2 and 6
to 2. To allow any further single departure, transfer 5 from 3 to
1 as well. Each singly held version needs one extra holder for that
guarantee. The independent checker enumerates all 64 subsets of the
six possible destinations for the three singletons. There are eight
minimal three-copy solutions for an unknown next exit, four minimal
two-copy solutions if 1 will leave, and a zero-copy solution if 2
will leave. These are bounds for unchanged whole records without
re-registration or other suppliers. Network tests cover the four
schedules above. The other placements are mathematical cases.

Across three synthetic profiles and four schedules, **612 of 648**
entry checks returned the complete requested origin set. All 120
online single-directory reads completed. The ring completed 96 of
120 full requests with all 24 deferrals in the adjacent schedules.
Those denominators describe this planned sequence. They estimate
no uptime probability.

## Measured costs

Each TCP connection carries one request and reply including four-byte
lengths on each side. A full V lookup costs 221 B at the client. A
forwarded record costs 60 B per traversed directory edge. An empty V
costs 23 B and an empty forwarded lookup 17 B per edge. An additional
record copy uses a 16 B handoff command and a 58 B placement exchange.
Thus the two-copy and three-copy repairs cost 148 and 222 B. They
retain the original records and deadlines.

The table counts the matched **ten successful F32 requests**. Setup
includes all registrations or placements, the controller's site reads
and membership updates. The additional entry checks are separate.

| Configuration | Setup calls / B | Discovery calls / B | Map and data calls / B | Total B |
|---|---:|---:|---:|---:|
| Single, online | 3 / 237 | 10 / 2,210 | 84 / 10,822,600 | 10,825,047 |
| Ring, opposite exits | 30 / 5,794 | 32 / 3,530 | 84 / 10,822,600 | 10,831,924 |
| Ring, targeted | 34 / 5,942 | 32 / 3,530 | 84 / 10,822,600 | 10,832,072 |
| Ring, full repair | 36 / 6,016 | 32 / 3,530 | 84 / 10,822,600 | 10,832,146 |

All three successful schedules add 22 internal directory round trips
across ten calls at slot 3. These are actual connection counts. The
three-copy schedule adds 7,099 B over a single online directory on
F32. For the highly compressible fixture the increase is 2,785 B on
a 35,848 B base. Neither result predicts WAN latency.

In the F32 warm sequence the lane bytes are 1,484,404 for 4,
131,672 for 5, 307,428 for 7 and zero for the final 4. The ring
clients write and reopen local states of 1,596,329 and 1,737,678 B.
The single control keeps the same pages in memory. File operations
on checkpoints, process startup, controller pipes and TCP/IP headers
are outside application traffic. The full-repair F32 checks of all
entries consume a further 154 exchanges and 17,934 B for 54 lookups.
The direct control has six additional lookups at 1,326 B.

## Evidence boundaries

`verify.py` independently derives masks from the earlier full read
receipts, follows each active ring in order, checks all per-peer
requests and replies, and matches the source ledgers, recovered
output digests, checkpoint sizes and deferred results. Service counters
record exchange count, framed request bytes and framed response bytes.
Member state rows are epoch and version mask with bit zero denoting
2. Routes give epoch, requested version, forwarded edge count and
completion flag. Load rows give version, output digest or null, ledgers,
per-site bytes, role mask, retained reference count, lease slack and
elapsed nanoseconds.

The experiment assumes a reachable initial entry, unchanged source
addresses, a serialized publisher and a shared monotonic clock.
Finding a new entry after losing the only known address, coordinating
membership without a controller, concurrent lookups, lease renewal
during handoff and durable directory state across a restart all remain
outside this experiment.
