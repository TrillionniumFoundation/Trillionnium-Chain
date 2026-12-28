# Finite check for a pinned TCV2 generation change

The standalone [checker](check_delivery.py) enumerates reachable states and
labelled transitions by breadth-first search to a fixed point. A reverse
search from every published state identifies the specific restart states
from which some successful continuation exists. The checked-in
[observations](observations.json) are reproducible with Python 3.10+.

```sh
python3 -B check_delivery.py > observed.json
cmp observed.json observations.json
python3 -B -O check_delivery.py | cmp - observations.json
```

## Projection and assumptions

The two ordered rosters are drawn from `fixture()` and `fixture(84, 3)`
in Chain commit `9cd1188d878b12d5c8696265c189149e58e47cbe`,
`scripts/cell_transition/test_cell_transition.py`. The ordered TCM1 labels
are short symbols distinguishing the five files across the two releases.
The real implementation uses complete identities. Three files persist,
one changes, and sorting moves one common member. Each file has chunk
lengths 16,384, 16,384, 1. A complete generation has 12 chunk positions
and 131,076 payload bytes. TSF1 needs only three new chunks.

There is one fixed campaign, two writer attempts pinned to revision 1,
one reusable reader slot and one replacement at revision 2. Writer
progress may interleave in any chunk order, including duplicate probes.
A paid probe can complete with a verified chunk or be interrupted. Restart
clears the in-flight request, retaining the shared stage and its debits.
Cache hits are collapsed into the readback step. The owner can refuse
a full readback, abort before publication, or publish only after successful
ordered readback and an unchanged revision. A stale writer cannot publish.

Source checks, owner-approved roots, matching content, atomic database
transactions, immutable detached views and correct complete-readback
results are premises. SQLite pages, actual byte validation and Python
scheduling are outside the state space. Functional tests exercise those
interfaces separately. No provider availability, fairness, uninterrupted
power, arbitrary database rollback, runtime activation or consensus safety
is assumed proven. The model does not execute a transfer or measure speed.

## Checked properties

For every reachable state the checker verifies single publication, complete
cache before selection, bounds on three counters and exact retained-byte
conservation over distinct keys. On every edge the checker enforces a
monotone cache, no refunds, a debit of exactly one probe and length plus
one byte per reservation, and stable reader binding. Each read step compares
the actual symbolic file and position against the pinned generation.
Publishing between two reads and stale competing writers are reachable
in every successful profile. This is a bounded safety check with existential
completion witnesses. Some runs can exhaust their entire budget or stop.

## Results

| Profile | Probes | Reserved B | Retained B | States | Edges | Can publish | Resumable states |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| Exact | 3 | 32,772 | 32,769 | 2,585 | 14,771 | yes | 0 |
| Extra probe only | 4 | 32,772 | 32,769 | 3,201 | 18,435 | yes | 0 |
| One short retry | 4 | 32,774 | 32,769 | 4,678 | 26,106 | yes | 84 |
| One full retry | 4 | 49,157 | 32,769 | 6,741 | 37,047 | yes | 168 |
| Bounded retries | 5 | 49,159 | 32,769 | 10,867 | 58,929 | yes | 336 |
| One probe short | 2 | 32,772 | 32,769 | 882 | 5,502 | no | 0 |
| One reserved byte short | 3 | 32,771 | 32,769 | 1,498 | 9,166 | no | 0 |
| One retained byte short | 3 | 32,772 | 32,768 | 2,324 | 13,892 | no | 0 |

The eight profiles cover 32,776 profile-state pairs and 183,848 labelled
edges, with zero invariant violations. These are counts over separate
profiles. A resumable state is a distinct immediate restart successor with
both workers idle, a nonempty partial cache and a path to publication.
This count is neither a probability nor an uptime statistic.

The three unique new chunks need at least 32,769 retained bytes, three
probes and 32,772 reserved bytes. Recovering from a single charged but
unfinished lookup also needs one more probe and the failed length plus one.
Two extra bytes allow retrying the one-byte tail. Allow 16,385 extra bytes
to cover any one of these three chunk lengths under serial lookups.
Repeated misses and racing workers need their own reserves.
