# Rolling two-version capacity with finite per-stage budgets

**Reserving 8,354 extra bytes per site during a child-only interval can avoid 25,272 bytes of repeated input across three sites.** This applies when the next version reuses the exact two earlier pieces per site. If that version introduces new content instead, its new bytes are unavoidable. Time-specific budgets matter even when peak capacity and total input allowance are identical.

This is an offline model of discrete placements. Its units come from the [static capacity model](../cell_v10b_cache_capacity/README.md), the [control lane sizes](../cell_v10b_split_metadata/README.md) and the [two-version piece sizes](../cell_v10b_warm_successor/README.md). The grandchild, publication calendar, treatment of controls and limits are new assumptions. All figures are calculated.

## Model

Let P, C and G be the parent, child and grandchild. There are four periods.

| Period | Versions required at the end | Per-site storage floor, B |
| --- | --- | ---: |
| 0 | P | 45,411 |
| 1 | P and C | 65,212 |
| 2 | C | 45,411 |
| 3 | C and G | 65,212 |

Three sites have fixed, disjoint assignments of two labels per content group from a six-piece representation. Any two sites can supply four different pieces for each required group. Each version in this model has its own distinct 11,447-byte control lane per site. Any two such lanes for a version complete its controls. This explicitly budgets two control images during overlap. The static study instead counted a single shared image for the pair. These per-version sizes are hypothetical.

Six raw content groups stay fixed, with piece lengths 96, 88, 90 and three times 4,177. Their two distinct pieces per group at each site occupy 25,610 bytes. One additional group changes between P and C. For G it either changes again to a new value or reuses P's **identical piece labels and bytes**. Each of those pieces occupies 4,177 bytes and incurs 4,212 input bytes including one 35-byte selector. A control lane costs its full size on every arrival. There is no lane selector or additional framing in this model. A repeated input is a label fetched again at the same site after its earlier copy was discarded. Keeping data locally is free of input charges. Distinct labels assigned to other sites are separate inputs.

Each site has independent ceilings K1, K2, K3 on stored bytes and B1, B2, B3 on incoming bytes. Period 0 is supplied separately, at 45,411 stored bytes and 45,901 incoming bytes per site. Inputs are indivisible. Unused allowances expire. Discarding is free and no-longer-required items can be discarded before new inputs at a transition. The required sets apply at the period boundaries. The model guarantees any two-site read at those boundaries, assuming the scheduled placements completed. It does not model an interruption within a transition, progression with a missing site, an extra staging area or continuous availability between boundaries.

C becomes available in period 1. The parameter `ready` specifies the first period in which new G pieces and the G lane may be loaded. Retaining P pieces when G will reuse them is always possible if there is room. Unless explicitly stated otherwise, the schedule is known in advance.

## Exact criterion and minimum input

Use d = 4,177, p = 4,212, L = 11,447, S = 45,411, O = 65,212 and A = 19,871. Here S and O are the single and overlapping storage floors. A is the price of two new pieces and one new lane.

Consider one site. The indicators e1 ≤ e2 in {0,1} say whether the G lane is already present at the end of periods 1 and 2. For a new G value, x1 ≤ x2 in {0,1,2} count G pieces already present then. For a returning value set x1 = 0 and let x2 count P pieces carried through period 2. Before readiness, both the lane indicator and any new G piece count must be zero. Retention of old P pieces is exempt from that timing condition.

| Period | Required storage | Input for new G | Input for returning G |
| --- | --- | --- | --- |
| 1 | O + d x1 + L e1 | A + p x1 + L e1 | A + L e1 |
| 2 | S + d x2 + L e2 | p (x2 − x1) + L (e2 − e1) | L (e2 − e1) |
| 3 | O | p (2 − x2) + L (1 − e2) | p (2 − x2) + L (1 − e2) |

A feasible schedule exists **exactly when** each site has an allowed tuple with all six entries within its ceilings. To see necessity, remove any optional load discarded before it is needed. For returning content, keep every P piece still in use at period 2 and count any other required copy at its next arrival. A P piece is mandatory at period 1, so keeping it to period 2 can replace any discard and reload within that transition. Unused older controls can be dropped. The resulting schedule has the table form and never increases any limit. Conversely, assign the indicated numbers to the site's two fixed labels, extend the early subset if necessary, and load the remainder at the last boundary. The resulting holdings meet every required set.

For a new value, any feasible schedule in the table costs 2A after setup, without repeats. For returning content the cost is A + L + p (2 − x2). The minimum follows by maximizing x2. For returning content, **zero repeated input** is possible exactly when the tuple is feasible with x2 = 2 at every site. Readiness of the new control lane can still prevent this. In the solver, minimum total input is the first objective and minimum peak storage breaks ties. The peak always occurs at period 1, possibly also later. Period 2 cannot exceed S + 2d + L = O. Sitewise optimization thus minimizes both the sum of input and, among those schedules, the aggregate peak.

## Calculated examples

Totals below cover the three sites after setup. Setup adds 137,703 incoming bytes and requires 136,233 stored bytes once. Repeated input is a subset of total input.

| Scenario | Peak stored B | Input B | Repeated input B |
| --- | ---: | ---: | ---: |
| New G available on its due date | 195,636 | 119,226 | 0 |
| Returning G, both old pieces discarded per site | 195,636 | 119,226 | 25,272 |
| Returning G, one old piece carried per site | 195,636 | 106,590 | 12,636 |
| Returning G, both old pieces carried per site | 195,636 | 93,954 | 0 |
| Returning G, different budgets on each site | 195,636 | 102,378 | 8,424 |
| New G, earlier input needed before the gap | 208,167 | 119,226 | 0 |

The 25,272 repeated bytes include 25,062 piece bytes and 210 selector bytes. Under the stated distinct-lane assumption, even a zero-repeat update requires one new G lane at each site.

### Three counterexamples

1. **Same peak and same cumulative budget, different repeats.** G returns and is ready at period 2. Every site has K = (65,212, 56,858, 65,212). With B = (19,871, 11,447, 8,424), period 3 cannot take the G lane. Taking it in period 2 uses all spare space and forces both P pieces out. Swap the last two allowances and a site can keep both pieces and receive the lane in period 3. Both arrangements are feasible. The repeated portion falls from 25,272 bytes to zero across all three sites.
2. **Equal byte sums can still be infeasible.** For new G ready in period 2, allowances of 9,935 and 9,936 add to exactly 19,871. Neither period can hold the indivisible 11,447-byte lane. One such site is enough to block the complete three-site placement.
3. **A static peak can be too small.** For new G ready in period 1, set B = (24,083, 15,659, 0) and K2 = K3 = 65,212. After paying for C, period 1 can accept exactly one G piece. Period 2 must take one more piece and the lane. This forces K1 ≥ 69,389. Raising K1 from 65,212 to 69,389 is sufficient when the pieces are ready in time. Delaying readiness to period 2 leaves the schedule infeasible even at that higher peak.

### One gap choice before the future is known

A separate variant withholds the choice between new and returning content until period 3. The same intermediate placement must work for both. No new G lane or piece is available early. Feasibility requires K1 and K3 at least O, K2 at least S, and B1 and B3 each at least A. These conditions suffice. The maximum number of P pieces that can be carried per site is min(2, floor((K2 − S) / d)). This minimizes the worst repeated amount, which occurs when G returns. A zero-repeat guarantee in both futures therefore needs K2 ≥ 53,765 at each site, in addition to the other bounds. It cannot lower the provisioned period-3 input budget for an unknown new value.

## Replay and independent check

Use Python 3.11 or later. The two scripts depend only on the standard library.

```sh
python3 -B rolling.py
python3 -B verify.py
python3 -B rolling.py --kind return --ready 2 \
  --site 65212 56858 65212 19871 8424 11447 \
  --site 65212 56858 65212 19871 11447 8424 \
  --site 65212 53765 65212 19871 0 11447
```

The six integers for each site are K1 K2 K3 B1 B2 B3. The default output reproduces [report.json](report.json) with all twelve scenarios, individual assignments, infeasible sites and the three unknown-future cases. In each site witness `early` is (x1,e1) and `gap` is (x2,e2).

The independent checker enumerates labeled holdings, including needless early copies, delayed discard and reacquisition. It computes input by direct set differences and repeated input by intersecting arrivals with all earlier holdings. It enumerates 4,784 single-site histories over both kinds and all three readiness choices. It compares optimum cost, peak, repeats and infeasibility on 24,696 budget tuples per case, or 148,176 comparisons. The grid includes every normalized threshold and failure below every positive floor. An additional 224 comparisons check one shared intermediate choice under an unknown future. The numerical checks are finite. The exact criterion follows from the schedule reduction above.
