# Retaining version declarations across partial Cell updates

The public [matrix switch](../cell_matrix_switch/README.md) experiment
found that requesting the two changed matrices in successive processes
cost 53,681 extra bytes of repeated JSON. This local adapter brings that
difference down to **70 bytes** when the child declaration remains
available. One slot suffices if a parent reread leaves the child in place.
Replacing the child on every parent read costs another 53,689 bytes
for the second child step.

## Experiment

Every profile starts with an empty receiver. P is the generation 2
parent and D its original generation 3 child with two changed matrices.
Direct ordering reads P, D, D, P. Both staged orderings read P, begin D,
read P, finish D, read D and read P. Beginning D stores the runtime,
rules, unchanged base and one edited matrix. The other edited matrix
arrives later. Left-first and right-first use the same D throughout.
Only complete versions are read as tensors.

The adapter stores the exact public owner JSON, with the exact parent
metadata and parent pin for D. The controller sends a fresh request
for each worker, including the digest of that immutable object, the
digest of the original complete command, the completion flag, the
member count and indices. Each framed envelope costs 70 bytes plus
one byte per requested member. A miss adds a 37-byte framed request
and a four-byte length before the full declaration. A hit reads the
complete declaration from the local file. The receiver reconstructs
and checks the original command byte for byte using its expected digest.
The same descriptor, chunk, complete-file and typed consumption code
runs as before. The cache contains public data only.

Logical control occupancy charges a 32-byte identifier per object
in addition to the 41,334-byte P or 53,648-byte D. At 53,680 bytes
either one fits. At 95,046 both fit. The receiver may use a just
fetched object immediately without admitting it to persistent storage.
The control budget is separate from the unchanged piece cache. It
does not count transient buffers, process memory or filesystem pages.

The new measurements are **48 local Python subprocesses**, 42 complete
reads and six partial steps. The checker compares each step against
the original piece requests, cache inventory, scan, typed digests,
selected snapshot and synthetic projection. It first verifies the
earlier 28 native V10b receipts against that same original experiment.
This adapter runs outside the production protocol. The native receipts
are prior observations, with no new Rust execution in this directory.

## Costs

Both staged orders gave the same costs below. The full trace includes
the initial cold P and both final reopens. “D transfer” includes only
calls that fetch new D pieces, with their commands and control misses.
The local byte totals exclude the final diagnostic receipt in each call.

| Trace | Control policy | Misses | Control traffic B | Control files read B | Control files written B | D transfer B | Full trace B |
|---|---|---:|---:|---:|---:|---:|---:|
| Direct | Original inline command | — | 190,114 | 0 | 0 | 578,203 | 2,288,246 |
| Direct | Replace at 53,680 | 3 | 136,729 | 53,648 | 136,316 | 578,277 | 2,234,861 |
| Direct | Keep larger at 53,680 | 3 | 136,729 | 53,648 | 94,982 | 578,277 | 2,234,861 |
| Direct | Both at 95,046 | 2 | 95,354 | 94,982 | 94,982 | 578,277 | 2,193,486 |
| Staged | Original inline command | — | 285,162 | 0 | 0 | 631,884 | 2,383,294 |
| Staged | Replace at 53,680 | 5 | 231,933 | 53,648 | 231,298 | 632,036 | 2,330,065 |
| Staged | Keep larger at 53,680 | 4 | 178,244 | 107,296 | 94,982 | 578,347 | 2,276,376 |
| Staged | Both at 95,046 | 2 | 95,494 | 189,964 | 94,982 | 578,347 | 2,193,626 |

The fixed 2,098,132 bytes of piece traffic in each full trace include
1,573,202 P and 524,318 D payload bytes, plus 612 bytes of request and
response framing. The first D call costs an extra 74 bytes relative to
the inline direct command. For two calls, a first envelope with four
indices and a second with one cost 70 bytes more than a single one
with five. The difference across the entire two-object trace is 140
bytes because a fresh P read was also requested mid-transfer.

Including diagnostic receipts, the two-object direct trace used
2,199,112 bytes. The staged traces used 2,201,469 and 2,201,468.
Receipt sizes vary with decimal CPU times and inventory. No elapsed
time gain, on-disk durability, WAN rate, operator diversity, activation,
fresh authorization, CPV4 or execution grant follows from this test.
Pins come from fixed public inputs.

## Exact finite cost

For version x define w(x) as its charged storage and m(x) as its body
size plus 41 miss bytes. The initial held set is empty. After serving x
from held set S, any subset of S union {x} satisfying the budget is a
legal next set. The transition costs zero on a hit and m(x) on a miss.
Minimize accumulated cost per next set, then add the mandatory envelopes
once. Induction on the request prefix is exact because the held set
determines all future legal actions and miss costs.

An independent check considers every interval between consecutive uses
of a version. Selecting the interval saves its miss charge and occupies
w(x) across each intervening cut. Every achieved hit requires that
interval to be held, and each feasible interval selection can be realized
by retaining only the indicated objects until their next use. Thus
maximizing saved misses gives the same optimum. The checker compares
both methods for all 254 binary traces of lengths 1 through 7 at seven
budgets including both sides of each capacity threshold, 1,778 checks.

For the staged trace at 95,045 bytes the optimum before envelopes is
177,814. At 95,046 it is 95,064. The single byte crosses an indivisible
object threshold. Other encodings can change it. Keeping the larger
object attains the optimum on the measured traces. For D, P, P with
one slot it pays 136,439 where replacing D costs only 95,064.
After the shared prefix P, D a deterministic one-slot policy cannot
know whether P or D will be reread next. A planner seeing that last
request retains exactly its object and pays 95,064 in either case.
The best deterministic worst-case extra cost is 41,375, obtained by
retaining D. These are offline arithmetic statements about the adapter.

## Reproduce

Use Linux, Python 3.10 or newer and the sibling matrix switch with
its listed public dependencies. The first command is read-only.
A new replay uses a fresh scratch directory on tmpfs and fresh workers.

```sh
python3 -B check.py
work=$(mktemp -d /dev/shm/cell-controls.XXXXXXXX)
python3 -B trial.py --out "$work/records"
python3 -B check.py --records "$work/records"
```

Each row contains the label, framed envelope length, control miss
request and response lengths, piece requests, framed diagnostic size,
elapsed nanoseconds and full report. The meta field records object and
command identifiers, hit status, occupied entries, and body reads and
writes. The two policy names are `replace` and `larger`. All files
used by providers and receivers are generated from the public fixtures
inside temporary directories. No sockets or external services are used.
