# Sizing a funded Cell lease before confirmation

This prospective development fixture reserves time for **two more blocks
of service** after every repair transaction satisfies native confirmation.
It creates a new contract before any original funding or copy. It never
edits a signed request or extends an existing obligation in place.

The [preceding comparison](../cell_repair_confirmations/README.md) kept
the version end at 12 and the repair deadline at 11. Only 6 of its
24 starting states offered one block of service at joint confirmation.
None covered two. The following controlled experiment compares two
alternative initial contracts and a one-block late start.

## Assumptions and tight bound

The public development base is `660e56ddb933c9a30740599d86ea932d07dc6f5e`.
The test uses the same three-member version and one separate native task
per missing member. Before funding, the owner knows an upper bound H on
the starting height and a guaranteed width q of new funding transactions
per block. The owner does not know which members will be missing.
The fixture fills those slots from the next block, has a complete
publisher, and assumes a stable active branch and no added delay for
validation or repair. All observed heights are before the first retarget.
The actual native confirmation rule requires six successors and twelve
units of additional work here. The design individually checks both
conditions on every transaction.

Let k be the smallest positive integer for which kq ≥ 3. With an
inclusive repair deadline D and exclusive version end E, the
componentwise minimum terms covering all three possible missing counts
in this model are

```text
D = H + k + 6
E = D + 2
```

If the start is at H and all three members are missing, no schedule
can place the final transaction before H + k. It cannot confirm earlier
than H + k + 6. Dispatching at that height requires at least D, and
the half-open service interval of length two requires at least E.
Conversely, packing each block up to width q places every possible
subset in at most k blocks. With six additional blocks and immediate
local dispatch, every subset has the required coverage. The unchanged
physical member terms already extend through exclusive height 16,
which covers every E in this design.

The bounded plan uses H in {4,5} and q in {1,2,3}. The common plan
assumes H = 5 and q = 1 for all cases, setting D = 14 and E = 16.
The original claim terms start at height 1. For an end E the storage
charge is therefore 651 × (15 + E − 1) byte-blocks for the three member
contracts plus the version. Additional byte-blocks relative to the old
terms are 651 × (E − 12). The extra charge is for the version claim
only. The development monetary caps stay fixed. No market price or
payment is inferred.

## Matched execution

Each of two backends receives all combinations of one to three missing
objects, width one through the number missing, and starting height four
or five. The on-time arms each have 24 cases. In every pair the original
task block, content, new funding transaction IDs, inclusion blocks,
observed tips, depths and work must match the preceding experiment.
Only alternative terms and their dependent identities and accounting
are allowed to change. [plan.py](plan.py) supplies those terms to the
same development constructors at preparation and all reopens.

[trial.py](trial.py) uses fresh Node, M12 and TCA3 stores per case.
It interrupts a child at the original visit 14, 16 or 18 and checks
state from closed database copies. New funding and native confirmations
precede dispatch. The original publisher is deleted before the last
process observes every transaction and rereads the version. Both
processes call the native service check with each of the next six
requested horizons. The checks describe the lease at the observation
height, not future network uptime.

The series also has 12 delayed controls. For every width and both
declared starting heights on each backend, all three members are missing
and the sponsor starts one block later than the bounded plan assumed.
The new transactions remain valid. The first repair is then due at D + 1.
The original effect stays pending. A longer version end alone cannot
supply permission for a new dispatch.

## Measured outcomes

| Initial plan | Cases | Two-block coverage at confirmation | Sum of remaining service blocks | Extra declared byte-blocks |
| --- | ---: | ---: | ---: | ---: |
| Original terms, previous series | 24 | 0 | 6 | 0 |
| Common terms | 24 | 24 | 92 | 62,496 |
| Capacity and starting height known | 24 | 24 | 64 | 44,268 |
| Bounded terms, sponsor one block late | 12 | 0 | 0 | 19,530 |

Across the 24 matched cases the bounded terms save 18,228 incremental
byte-blocks and give up 28 blocks of aggregate spare coverage against the
common plan. These are sums over independent fixture worlds, not an
observed time series. Every delayed control stops before another repair
hold or copy. The original member and root claims remain. No real
transaction payment, model execution, finality, storage market,
independent operator or production throughput was measured.

## Reproduction and limitations

Run from this directory with the three related experiments present in a
matching checkout. Python 3.11+ is sufficient for offline verification.

```sh
python3 -B validate.py
python3 -B test_plan.py
```

A new run requires Rust 1.95.0 and the locked Cargo dependencies. Use a
fresh output directory.

```sh
python3 -B trial.py --offline --out replay
python3 -B validate.py replay
```

The original development control library was retained. Three attempts to
rebuild the isolated marker library ended with SIGKILL before any series
ran. After temporary build caches were moved or compressed, the same
profile produced the required library. The cause of the signals was not
independently established. The observed build used one Cargo job, Node
optimization level zero, 512 codegen units, debug assertions and overflow
checks. The native SQLite loader boundary remained unqualified.

An operational reservation would have to cover delivery, validation,
reorganization, producer participation, competing demand and service
delays. If bounds are missing or the native member terms cannot cover
the planned horizon, this calculation cannot promise timely recovery.
