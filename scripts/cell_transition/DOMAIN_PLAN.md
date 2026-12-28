# Minimum static CRS1 placements for declared failure domains

[domain_plan.py](domain_plan.py) constructs an input for
[fault_domains.audit_release](fault_domains.py). For each TCM1 identifier
and chunk ordinal, place all six distinct RS(6,4) rows, counting a row
stored in two domains twice. At least four distinct rows must survive
any set of up to f unavailable domains. Each domain can store any subset.
No movement, recoding, full replicas or cross-chunk credit is assumed.

| Domains | f = 0 | f = 1 | f = 2 | Minimum peak at f = 2 |
| --- | ---: | ---: | ---: | ---: |
| 1 | 6 | — | — | — |
| 2 | 6 | 8 | — | — |
| 3 | 6 | 6 | 12 | 4 |
| 4 | 6 | 6 | 9 | 3 |
| 5 | 6 | 6 | 8 | 2 |
| 6 to 16 | 6 | 6 | 6 | 1 |

The entries count complete CRS1 records per chunk. With no losses six
are necessary and sufficient. One loss and two domains require four in
each. For one loss and at least three domains, distribute six single
copies with at most two per domain. For two losses and three domains,
each domain may be the sole survivor. At six or more domains a separate
domain per row suffices.

For two losses and d equal to four or five, call a row stored in just one
domain a singleton. No pair of domains can contain three singletons, as
their simultaneous absence would leave at most three distinct rows. With
at least three singletons they must therefore be in distinct domains.
Thus s, the singleton count, is at most d. The cost is at least 12 - s.
To attain 12 - d, every domain needs one singleton and every other row
exactly two copies. Losing the two domains holding any doubled row loses
that row and both singletons, contradicting the recovery condition.
Hence 13 - d records are necessary. The four-domain construction puts
three disjoint pairs in three domains and a transversal in the fourth.
The five-domain construction puts four singletons in separate domains and
a copy of each of the two extra rows in the fifth, with their other copies
in two different singleton domains. Every pair of absences loses at most
two rows. All constructions also attain the ceiling of copies divided by
domain count for the single-chunk peak.

For a release use the pinned TCV2 wire and independent approved pin,
a tuple of unique domain labels, and real CRS1 byte budgets by label.

```python
from domain_plan import plan_release
from fault_domains import audit_release

plan = plan_release(wire, pin, tuple(budgets), losses=2)
report = audit_release(wire, pin, plan, budgets, losses=2)
```

A record for s content bytes costs 81 + ceil(s / 4) bytes. Summing the
per-chunk lower bounds with these positive costs proves the byte minimum
for unconstrained placements. Groups are assigned in descending size to
domains in ascending order of bytes already assigned. Any two domains
receive increments in the opposite order to their current loads, so the
new absolute gap is at most the larger of the previous gap and the gap
between their increments. Group sizes differ by at most one. The final
load range is therefore at most the largest record size. This does not
optimize per-domain budgets. If report.plan_fits is false, this assignment
does not fit. Other assignments might. Check before allocating storage.

On the repository vector, the two-loss totals for 3, 4, 5 and 6 domains
are 404928, 303696, 269952 and 202464 bytes. Run the following at the root.

```sh
python3 -B -m unittest discover -s scripts/cell_transition -p test_domain_plan.py
```

This is a static arithmetic result. It issues no provider requests and
measures no live storage or transfer. Labels do not establish administrative
independence. Authentication, availability over time, repair, renewal,
persistence, activation and service costs need separate evidence.
