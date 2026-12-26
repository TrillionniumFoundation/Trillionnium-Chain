# Packing Cell components for several readers

In these finite synthetic workloads a change in reader count changes the
best placement. At 16 readers and one directory a single-reader layout
pays for larger transfers on every reader but saves only one provider's
announcement. The effect also depends on how often the same group is read
between revisions. The [design](design.md) fixes the demand, comparison,
endpoints and decision rule. This experiment changes no network wire
contract, model authority or production placement.

## Exact statement for the earlier fit

For group I let r, p and m be the fitted counts of reads, announcements
and misses in one reader's trace. The provider announces once per
directory per change. For n readers with this same marginal trace law
and d directories the plug-in total in application bytes is

```math
 C_I(n,d) = n[7257 d r + (358+|I|)m] + 10597 d p.
```

Here |I| denotes total payload bytes. We add group costs over a static
partition of 48 components, within two context domains and a 16 KiB cap.
The constants and prices come from the
[one-reader cost model](../manifest_packing_v1/README.md). Linearity of
expected cost does not require independent readers. It does require
a common provider publication count and unshared reader caches.
Let t be the fraction of mixed windows, with point reads in the remaining
windows. Interpolation mixes *whole cold windows*, preserving the
frequency tables at both endpoints. A switch inside a window can change
the misses and is outside this statement.

For a layout L write C(L) for its cost, O for the cheapest feasible
layout under the same conditions and g for an upper bound on C(L)/O - 1.
The following argument gives a finite certificate on the box
1 ≤ n ≤ 16, 1 ≤ d ≤ 4, 0 ≤ t ≤ 1.

1. For any fixed feasible comparison layout J, the difference
   C(L) − (1 + g) C(J) is affine in each coordinate separately. Repeated
   linear interpolation expresses each interior value as a convex
   combination of its eight corner values.
2. At each corner compute the exact optimum by shortest paths on
   component boundaries. If C(L) ≤ (1 + g) O there, the same inequality
   holds against every J there. Interpolate separately for every J,
   then take the least cost J at the interior point. All costs are positive.
3. Conversely those corners belong to the box. Pick the two corners with
   16 readers, point reads at the smallest d and mixed reads at the largest d.
   Minimizing the larger normalized cost over just this pair is a lower
   bound. The existing integer Pareto dynamic program keeps undominated
   cost pairs for each prefix. Appending the same suffix preserves dominance.
   A tied path can be replaced by one representative for this pair.
4. Check the selected witness against **every** corner using integer
   fractions. If the upper and lower bounds are equal, the layout is
   minimax for this box. Otherwise the procedure stops without certifying
   optimality. The same proof holds with d fixed and four corners.

[Certificate](certificates.json) values are exact ratios. Rounding is for
display only. Costs are fitted on the old point and mixed split, with
no observed network throughput in the objective.

| Directory scope | Groups | Terminal pair frontier | Worst fitted excess |
|---|---:|---:|---:|
| 1 through 4 | 12 | 745 | 36.0380% |
| 1 | 14 | 667 | 27.7429% |
| 2 | 11 | 771 | 20.6711% |
| 3 | 10 | 782 | 14.9294% |
| 4 | 9 | 547 | 11.6428% |

## New counts and the exception

The [new counters](fanout.json) came from the standalone Colab Tesla T4
run. The accelerator used 223,795,200 peak allocated bytes. Its 81,442-byte
file had SHA-256
`8ca10b9413ba0fd29ae3231c37d2a1ed99d7f44e1c7297a5b648b3b6094857b6`.
An independent CPU implementation generated the same six trace digests,
4,644 interval-count triples and 72 score rows. At each step the CPU
first dirties affected groups in every reader cache. Then each reader
pays for a lookup on each requested group and fetches the dirty ones.
Counting publications once matters even if all sixteen readers miss.
Each of the 72 cells in the comparison has its own exact static oracle.
The table reports percentage excess in the **worst** cell of each panel,
not an average transfer saving.

| Seed and demand | Single reader fit by d | Multi-reader fit by d | Shared layout | Width 1 | Width 3 | Width 6 |
|---|---:|---:|---:|---:|---:|---:|
| 93261591 ordinary | 44.95 | 28.62 | 36.55 | 339.24 | 58.07 | 59.33 |
| 93261592 ordinary | 44.29 | 27.98 | 36.07 | 339.11 | 58.03 | 58.21 |
| 93261591 hot | 10.98 | 24.60 | 35.23 | 334.93 | 56.73 | 0.00 |
| 93261592 hot | 11.12 | 24.84 | 35.33 | 336.18 | 57.05 | 0.00 |

The primary comparison passes in both panels. The hot-module case reverses
the ordering. A six-component group attained the exact oracle on all 24
hot cases. A change of locality can therefore matter more than knowing d.
The fitted bound applies only to its fitted frequencies. The fresh shared
layout reaches 36.55%, above the fitted 36.0380%. Generalization to real
accesses, catalog bytes, churn, execution permissions, loss, routing and
model compatibility still need separate measurements.

From this directory run the following with Python 3.11 or later and NumPy.
The replay reads generated demand only. The T4 entry in demand.py
uses last-write and prior-read indices as a separate counting algorithm.

```sh
python3 -OB certify.py | cmp - certificates.json
python3 -OB replay.py fanout.json
python3 -OB test_certify.py
python3 -OB score.py fanout.json --rows
```
