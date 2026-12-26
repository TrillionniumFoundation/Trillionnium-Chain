# Waiting for both the original and the repair funding

This experiment asks whether a release can still offer two service blocks
when the sponsor waits for all **four** initial storage transactions to
confirm before any storage effect, and also waits for every repair payment
source before dispatch. The term "funding" refers to development tasks.
The run makes no beneficiary payments.

The [earlier lease experiment](../cell_planned_lease/README.md) waited for
the **new** tasks only. Its 24 on-time cases per policy cannot be counted as
evidence for this stronger business rule. The new experiment retains the
original version and membership structure and uses the longer fixed terms
chosen before any storage effect. The last eligible repair height is 14.
The version and member claims all expire at exclusive height 16.

## Order of events

1. An external sponsor chooses a width q in 1 through 4 and a reserve p in
   0 through 3 before knowing which of the three members will need repair.
   It sends the original four transactions, followed by p spare tasks,
   filling blocks from height one with no gaps in the account sequence.
   Each spare has the same 200-unit denomination. Only an observed missing
   object can be assigned a separate repair request.
2. At each new tip the public Node confirmation API checks every submitted
   transaction. Both depth and cumulative successor work must meet policy.
   Once the first four tasks have confirmed, a new process starts retention.
   It exits at one of four instrumented checkpoints from the
   [original recovery experiment](../cell_budget_recovery/README.md).
   A closed-store snapshot records all event roots and physical holdings.
3. A new process reopens the stores, repeats the confirmation observation
   and reconciles each member. When the outstanding demand cannot fit in
   time it sends no additional tasks and dispatches no partial repair.
   Otherwise it sends only the deficit and waits for all tasks required for
   the complete result. Surplus tasks have no claim against this release
   and may still be unconfirmed at observation.
4. Each successful dispatch verifies the whole version and tests native
   availability for requested horizons one through six. A closed snapshot
   is checked, the original source is deleted, and a new process repeats
   confirmation, reconciliation and the native service queries. A stopped
   scenario must retain the original incomplete state with zero new holds.

## Earliest possible reveal

Let L be the last inclusion height allowing the required confirmation
before dispatch. Before the first retarget, the authenticated and growth
development backends require six successors and twelve additional units
of work at two per block. Here L = 14 − 6 = 8. For every included
transaction the observer measures the native decision and the two
quantities independently. The explicit development clock, identity
of each transaction and inclusion block, generation and active tip are
checked. All observations have zero finality and execution authority.

The earliest time that the sponsor can learn the missing count m is
S = ceil(4/q) + 6. Its first post-reveal transaction can enter at S + 1.
All p spare tasks are already included by S. At most q max(0,L−S)
new tasks can fit after reveal. The earliest possible service height is

- ceil((4+m)/q) + 6 if m ≤ p, using the earliest m spares, or
- S + ceil((m−p)/q) + 6 if m > p, provided that this is at most 14.

The minimum ex ante number of spares that covers every possible m is
max(0,3 − q max(0,L−S)). For widths 1, 2 and 3 this is three. For
width 4 the original confirmation arrives at height 7. All three repairs
can still be included in height 8 without any advance spares.

## A calendar with irregular slots

[reservation.py](reservation.py) also handles a finite sequence of known
nonnegative task capacities through L, original task count O, maximum
repair count M, fixed confirmation lag c and additional observation delay d.
The distribution of m is unknown. This is a single stable branch with
interchangeable slots, available bytes, no competing account writer,
immediate dispatch and no change of work per block.

Let A denote the first height with cumulative capacity at least O.
If A does not exist, A+d exceeds L, or total capacity is below O+M,
there is no guarantee. Otherwise the first possible reveal is S=A+c+d.
Let V be the sum of capacities strictly after S through L. The minimum
required advance funding is max(0,M−V).

Necessity follows from the original transaction count, the information
available before reveal and the post-reveal slot count. For sufficiency,
pack the originals as early as possible. Total capacity less V minus O
leaves at least max(0,M−V) slots before or at reveal. Fill that many
spares. For each observed m, assign up to m spares and pack any deficit
into the remaining V slots. Everything required has then been included by
L and is confirmed by L+c. This schedules tasks only. It gives no storage
service guarantee in the absence of the other assumptions.

An independent finite search enumerates all feasible allocations of
original, spare and unused slots for each of 3^8 calendars using capacities
0, 1 or 4, with observation delay 0 or 1. States with identical counts,
reveal height and advance cost are merged. All 13,122 optima agree with
the formula. There are 993 infeasible calendars, 729 requiring zero,
722 requiring two, and 10,678 requiring three advance tasks. One-spare
examples with two slots in the last block are separate unit tests.

## Matched results

Each row spans both development backends, four widths and the four cuts
with 3, 2, 1 or 0 objects missing. The first four rows are disjoint.
The last row selects observations by q alone from the first and fourth
rows. It is a pre-outcome decision rule, not 32 extra runs.

| Reserve | Two service blocks available | Extra tasks | Unused | Unconfirmed among unused | Extra transaction bytes | Implied service blocks | Directly checked, capped at six |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 14/32 | 12 | 0 | 0 | 2,868 | 74 | 60 |
| 1 | 20/32 | 38 | 20 | 14 | 9,082 | 126 | 102 |
| 2 | 26/32 | 66 | 36 | 22 | 15,774 | 176 | 142 |
| 3 | 32/32 | 96 | 48 | 34 | 22,944 | 220 | 180 |
| Minimum for q | 32/32 | 84 | 36 | 28 | 20,076 | 184 | 156 |

The minimum policy retained two blocks of service in all 32 selected
cases with 12 fewer extra tasks than a universal three-spare rule.
The difference is 2,868 encoded transaction bytes and 2,400 units of
nominal task value. Both policies used 48 tasks and copied 10,280 bytes
of repairs. Deferral gave up 36 aggregate blocks of implied service
coverage. It also increased confirmation calls from 356 to 392. Neither
policy dominates on every cost. Horizon counts describe the terms at
observation, with no subsequent network uptime measurement.

Across the 128 actual cases there were 1,444 native confirmation batches
and 7,358 individual observations. 92 releases completed. 36 were stopped
at the funding check and remained pending. 108 of 212 extra tasks led to
a repair claim. Unused includes all spare tasks with no assigned repair,
including cases where some funding had matured but the whole release
could not be restored. No inference about refunds or use on other releases
is made.

## Verification

The public baseline is 660e56ddb933c9a30740599d86ea932d07dc6f5e.
Keep the sibling budget, window, confirmation and planned lease studies.
From this directory, use Python 3.11 or later for offline review.

```sh
python3 -B account.py
python3 -B test_reservation.py
```

For a new Linux run with Rust 1.95.0, an offline locked dependency cache
and sufficient temporary storage for the two isolated test builds, run
the repository preflight from its root, return here, then use a fresh
output directory.

```sh
python3 -B pipeline.py --out replay --offline
python3 -B account.py replay
```

The retained run checked and reused both matching library sets and
the interruption caller from the planned lease study. Only the external
sponsor was relinked. Its combined source is generated by pipeline.py.
Interruption uses a separate instrumented library. All normal funding,
confirmation, recovery and offline reads use the original library.
The development SQLite loader remains unqualified. No competition for
slots, external payment, independent sponsor, reorganization, WAN delay,
retarget, real checkpoint or execution permission is represented.
