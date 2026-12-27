# Readability and repair deadlines across repeated domain losses

**A readable collection may carry a missing piece indefinitely.** With one two-position domain and four single-position domains, the example needs 21,439 repair-budget bytes per round to keep serving all groups. Raising the requirement to restore every lost copy within two rounds raises the minimum to 34,075. An isolated loss and a continuing sequence have different costs.

The calculations use eight groups from the [static placement model](../cell_v10b_cache_capacity/README.md). They extend the [finite-state supply analysis](../cell_v10b_sustainable_supply/README.md) to missing pieces with ages. This is a deterministic model of immutable pieces. All results below are analytical or exhaustive small-instance checks.

## Accounting and calendar

Each group has six distinct labeled positions and remains readable with any four. Every group uses the same partition of positions into domains. For example, 2+1+1+1+1 means a single event in the large domain removes two positions from **each** group. A domain can represent a shared physical dependency. The partition is an input, with no independence or probability assumption.

Initially all positions are present. In each round at most one domain loses its contents. An empty replacement becomes available for repairs immediately. The test requires all groups to be readable just after the loss, before new repairs, and again under the next possible loss. A repair restores a whole missing position at its assigned location. All decisions use only the past and the current loss. Unspent budget expires. No allocation can split one piece over multiple rounds.

In the deadline variant, a missing position must be restored by the end of its Rth round, counting the loss round as round one. If the same position is still absent when its replacement domain loses contents, its original age stays in force. The readability-only variant imposes no completion date.

The eight extent sizes are 96, 88, 90 and five times 4,177 bytes. The six positions occupy 126,954 extent bytes in total. For this model the repair cost per position is the extent length plus a hypothetical 35-byte work record. Write wᵢ for that cost in group i and W = Σwᵢ = 21,439. The budget covers restored output and this record. All source reads and reconstruction are assumed locally available. This omits source-byte reads, CPU, control images, placement changes, cross-domain link limits, auxiliary storage and elapsed time. The numbers give no physical bandwidth or duration estimate.

## Least uniform budget for all loss sequences

| Domain sizes | Readability only | R = 1 | R = 2 | R = 3 | R = 4 | R = 5 | R = 6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3+2+1 | Infeasible | Infeasible | Infeasible | Infeasible | Infeasible | Infeasible | Infeasible |
| 2+2+2 | 42,878 | 42,878 | 42,878 | 42,878 | 42,878 | 42,878 | 42,878 |
| 2+2+1+1 | 42,878 | 42,878 | 42,878 | 42,878 | 42,878 | 42,878 | 42,878 |
| 2+1+1+1+1 | 21,439 | 42,878 | 34,075 | 29,863 | 29,863 | 25,782 | 25,651 |
| 1+1+1+1+1+1 | 21,060 | 21,439 | 21,439 | 21,439 | 21,439 | 21,439 | 21,439 |

The first row fails at the loss itself, regardless of the repair allowance. The following cases exhaust partitions with at most two positions in a domain, up to ordering.

### One further loss

Let H be the set of absent positions of one group after repair. For every possible next domain D the exact condition is |H ∪ D| ≤ 2. Starting full, suppose a domain of size a is lost first. The least number of positions in that group that must be restored before another loss is max(0, a + b − 2), where b is the largest size of a different domain. The same domain losing contents again cannot remove more than a positions in this first step. This one-step requirement can underestimate long-term needs. With six singleton domains it is zero.

### Two or more two-position domains

Every absent position after repair must belong to each two-position domain. The domains are disjoint, so no position may remain absent. A two-position loss costs 2W, and restoring every loss immediately attains that budget on every sequence.

### Exactly one two-position domain

Call the two-position domain D. Only positions in D may remain missing after repair, and at most one such position per group can be left. Any singleton loss must be repaired in its own round. The readability-only minimum is W. After losing D, restore one of the two positions in each group. On a repeated loss of D, give priority to a previously missing position.

For any finite R, let M(R) be the minimum possible maximum load when partitioning the eight indivisible weights into R bins. Empty bins are allowed. Then the exact per-round capacity is **W + M(R)**.

* For necessity, lose D once, then lose a singleton in each of the next R−1 rounds. In the first round at least one repair per group is mandatory. In every later round all new singleton losses require immediate service. Those mandatory repairs consume W in each round. The remaining one position per group from the first loss must fit into the residual capacities of these R rounds. This requires at least M(R) in each uniform residual allowance.
* For sufficiency, on loss of D immediately repair one position in each group, taking any previously missing position first. Assign the remaining pieces to their bins, using the first bin immediately. In a later round restore any new singleton losses and execute the next bin. If D is lost again before completion, all still-missing positions are repaired in the mandatory first pass of that round. Restart the bin schedule for the new losses. Every older deadline is respected.

For R = 2 the optimal additional loads are 8,803 and 12,636. Five pieces cost 4,212 each, so at least three must share a bin. For R = 5 the three small pieces can occupy three separate bins alongside the five large pieces. The largest bin costs 4,343. At R = 6 the small pieces fit together in a sixth bin and the largest bin costs 4,212. Since M(R) cannot drop below one full large piece, **25,650 bytes per round cannot guarantee any finite deadline** in this layout. At 25,651 the shortest guaranteed deadline is six rounds.

An isolated loss of D followed by quiet time can be fully repaired in two rounds at W per round. Repeated singleton losses can consume that same W indefinitely. This distinction explains why the isolated two-round result gives no deadline guarantee under continued arrivals.

### Six singleton domains

For readability only, partition the eight groups into six bins and maximize the smallest bin load. Let that optimum be λ. The exact budget is **W − λ**.

* Assign each group one position that may stay absent, using a maximizing partition. When a domain is lost, restore all pieces except those assigned that optional position. Each group retains at least five pieces after repair. Any next loss leaves at least four. The maximum repair cost is W − λ.
* Before a possible loss, every group may have at most one missing position. Their missing weights across domains form a partial assignment. Some domain has missing weight at most λ, since assigning the remaining groups cannot lower the smallest bin. A new loss in such a domain adds at least W − λ to the outstanding weight. If capacity is smaller, repeating this choice increases outstanding weight every round. The maximum possible safe outstanding weight is W. This proves the lower bound for policies required to work on every sequence.

Here λ = 379. At least one of the six bins must lack a large piece, and the three small weights sum to 379. One bin for the small pieces and one for each large piece attains this bound. In the resulting policy some positions can remain missing as long as the collection is required only to stay readable.

With a deadline of one to six rounds, repeatedly visit the six domains in order. Every lost position must have been restored before its next visit. Each round therefore creates W fresh work. Over n rounds at least (n − R + 1) W is due by the last round for n ≥ R. Letting n grow proves the uniform lower bound W, attained by immediate repair. The formula here makes no claim for singleton deadlines longer than six rounds.

## Verification

Run from this directory with Python 3.11 or later.

```sh
python3 -B bounds.py
python3 -B verify.py
```

The first command reproduces [report.json](report.json), including optimal partitions and one-step requirements. Its dynamic program merges partial assignments with identical sorted bin loads. Future items depend only on those loads. The checker independently enumerates unlabeled partitions and verifies the witnesses. It also executes the full-size policies across every reachable omission and age state. Across the four feasible layouts and seven deadline settings this visits 207 state instances and 1,291 transitions including quiet rounds.

The independent small-instance calculation starts with explicit missing labels and ages. It enumerates all subcollections of repairs, discards end states unable to withstand the next possible domain loss and records each actual cost. The least sustainable budget is the fixed point of the following recurrence, starting with V₀ = 0 on states that meet the next-loss condition.

```text
Vₙ₊₁(s) = max over losses D of min over feasible repairs a
           max(cost(a), Vₙ(successor(s,D,a)))
```

By induction each value is the smallest peak covering n more loss rounds while preserving the next-loss condition. The values rise monotonically through a finite set of repair prices. At stability a minimizing choice for every loss maps the current state to another within budget. The iteration therefore certifies indefinite readability under the stated timing. The recurrence includes every single domain loss and the empty event for a quiet round.

The checker covers 92 small profiles with 3,359 labeled or symmetry-reduced states. In the six equal-weight singleton case, the readability-only requirements by horizon reach 0, 3, 4, 5, 5. A deadline of two rounds gives 0, 3, 4, 5, 5, 5, 6. A short prefix can agree while the sustainable budgets differ. The reduction in those two cases permutes identical groups and singleton domains only when the remaining holes have the same age. The full-size results rely on the proofs and explicit witnesses above.
