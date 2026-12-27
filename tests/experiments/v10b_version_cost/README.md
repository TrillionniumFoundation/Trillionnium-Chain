# The cost of serving the same confirmed models with fewer predictions

**Fewer child predictions did not produce a reliable speedup.** The original prefix rule saved 59 of 390 child predictions and added 50 invocations of the Python oracle. It lost all eight direct wall-time comparisons in the first set and won five of eight in the reverse set. In a separate adjacent comparison the cutoff was slower in 12 of 16 blocks. The extra checks on 3,855 model coefficients per call explain why a saving in row arithmetic can disappear.

This is a consumer-side replay of the [frozen old72 → new72 decisions](../v10b_version_net/README.md). The 29 files and 390 inputs are already exposed. Only timing observations are new. No target labels enter the consumer. The conditional two-class rule returned the child for nine files with 145 outputs. Every other file kept its parent output. Neither the child nor this rule receives a new acceptance decision, price or deployment authorization.

## Same order and outputs

The [plan](PLAN.md) fixes the comparisons, order, timing and selection. The [driver](measure_cost.py) first reconstructs both models and requires byte-identical readback of the earlier public evidence. The complete 390 old predictions always use one call per file. No cross-file pooling is allowed. For a file with parent counts p and child prefix counts q define

    D = max(0, p[0] + 1 − q[0]) + max(0, p[2] + 1 − q[2]).

Each further child prediction can fill at most one slot. If D exceeds the number r of remaining rows, the file must retain the parent. A switch is possible exactly when the final D is zero. No partial file is delivered.

* **parent** returns only the old outputs. It has a different result and gives a single-model cost reference.
* **full** scores every child input in one call per file.
* **initial** checks feasibility once. Since D initially equals n − p[1] + 2, files with fewer than two parent M04 outputs decline immediately. It scores each remaining file in a single call.
* **batch1** calls the original prefix implementation, requesting min(r, r − D + 1) at each feasible step. It stops at the earliest conclusive decline given only prediction counts and file order.
* **batch2 through batch16** request min(r, max(m, r − D + 1)) for their fixed minimum m. A crossing beyond the first conclusive decline can only occur in a step widened to m. At most m − 1 additional rows are read per declined file.

All seven comparisons return exactly the same 29 decisions and 390 output bytes as full evaluation, validated on every pass. The [trace](sample/profile.json) begins each file with the parent request size followed by contiguous child request sizes. The batch1 trace is identical to the original 79 requests. The initial check declines seven files. Parameter, mask and feature checks remain in every call.

## Direct timing

The two periods contain 16 rotations of eight alternatives under two timer configurations for 256 measured passes. In every period each alternative appears once at each traversal position, four times with the direct timer first. The second period reverses the corresponding traversal and interleaving. Setup includes one warmup per arm and timer. All observations are retained.

Wall milliseconds below are medians of complete passes through the original unmodified oracle. Ratios are the median of the eight paired ratios to full within each period. Ratios below 100% are faster. These differ from ratios of marginal medians. Child calls and rows exclude the common 29 parent calls and 390 parent rows. Both wall and process CPU times include those parent calls, request preparation, scheduling, copying output bytes and recording request sizes. They exclude artifact restoration, pre-grouping, the independent post-run assertions and storage of the measurements.

| Policy | Child calls / rows | First ms | Wall ratio | Wins | CPU ratio | Reverse ms | Wall ratio | Wins | CPU ratio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| parent | 0 / 0 | 75.970 | 50.30% | 8/8 | 50.31% | 84.773 | 46.82% | 8/8 | 46.82% |
| full | 29 / 390 | 154.969 | 100.00% | ref | 100.00% | 166.666 | 100.00% | ref | 100.00% |
| initial | 22 / 375 | 151.704 | 96.74% | 5/8 | 96.74% | 190.341 | 103.75% | 4/8 | 103.82% |
| batch1 | 79 / 331 | 166.445 | 108.63% | 0/8 | 108.63% | 163.474 | 95.20% | 5/8 | 95.38% |
| batch2 | 75 / 336 | 165.853 | 105.69% | 0/8 | 105.54% | 191.987 | 108.83% | 3/8 | 107.95% |
| batch4 | 63 / 348 | 156.897 | 121.66% | 1/8 | 121.61% | 184.988 | 98.76% | 4/8 | 98.82% |
| batch8 | 45 / 364 | 162.156 | 111.15% | 1/8 | 111.15% | 228.516 | 110.56% | 4/8 | 100.60% |
| batch16 | 29 / 370 | 155.495 | 100.26% | 4/8 | 100.26% | 158.773 | 91.59% | 7/8 | 91.76% |

The initial check won the first median comparison and was [recorded](sample/selection.json) before starting the reverse period. It was slower than full on the reverse paired median. The retrospective reverse winner batch16 was a little slower on the first paired median. This is one shared host with variable timing. There is no consistent best policy demonstrated across the two periods.

## Exclusive wall times

A separate in-memory copy of the pinned [oracle function](../../../formal/pon-nakamoto-v1/model_evolution_oracle.py) includes eight added clock or accumulation statements. Removing them must recover the exact function source. The code uses the same helpers, masks, coefficients, inputs and control flow. The final column is the paired median ratio of that observed pass to its uninstrumented counterpart. This is a control for perturbation and host variation. It does not identify clock overhead by itself.

The first six times are child-only milliseconds. Arguments include gathering the ordered feature references and recording request size. Parameters include coefficient length and range, conversion and the mask check. Setup selects enabled experts and forms matrix views or slices. Feature checks include shape, clipped integer bounds and bias. Execution computes router, base and selected expert logits, applies tie handling and appends the answer. Call residual includes dispatch, unassigned loop work and timestamp overhead. Decision time covers file choice and control flow with child request intervals subtracted. Output is the final append of decision bits and answers. The two latter columns cover the application for the entire pass. Parent stages and outer residual are retained separately. Individual medians need not add up. Each original measured partition sums exactly to its own wall time.

| Period | Policy | Arguments | Parameters | Setup | Features | Execution | Call residual | Decision | Output | Traced / direct |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| first | full | 0.118 | 9.792 | 0.292 | 8.394 | 56.171 | 0.324 | 0.297 | 0.062 | 99.85% |
| first | initial | 0.125 | 7.508 | 0.220 | 8.626 | 55.774 | 0.274 | 0.276 | 0.070 | 101.05% |
| first | batch1 | 0.205 | 26.638 | 0.712 | 7.863 | 49.422 | 0.483 | 0.579 | 0.066 | 100.31% |
| reverse | full | 0.191 | 9.816 | 0.361 | 8.817 | 56.695 | 0.386 | 0.387 | 0.092 | 93.57% |
| reverse | initial | 0.132 | 7.455 | 0.227 | 8.838 | 58.099 | 0.320 | 0.348 | 0.079 | 97.45% |
| reverse | batch1 | 0.342 | 27.235 | 0.838 | 8.627 | 52.551 | 0.604 | 0.932 | 0.094 | 102.66% |

In the first period the median parameter check per call was 0.338 ms for full and 0.337 ms for batch1. The median feature-check plus inference cost per row was 0.166 and 0.173 ms respectively. An extra 50 checks at 0.337 ms cost about 16.85 ms. Saving 59 rows at 0.166 ms saves about 9.79 ms. This is an explanatory constant-cost calculation. The measured direct and segmented passes are separate and the calculation is not an attribution of every nanosecond.

## Supplementary close pairs

After observing the inconsistent signs, we fixed [one further comparison](PROXIMITY.md) of just A = full and B = batch1. The [supplement](proximity.py) preserves the original timer and byte checks. It runs 16 alternating ABBA and BAAB blocks, a further 64 direct passes. Each block compares the sum of the two B times with the sum of the two A times. Equal numbers of samples and equal sums of positions cancel an additive affine time trend in the difference of sums, subject to the same trend affecting each arm. Nonlinear host effects can remain.

| Order | B faster | Min wall ratio | Median wall ratio | Max wall ratio | Aggregate wall ratio | Median CPU ratio |
|---|---:|---:|---:|---:|---:|---:|
| ABBA | 3/8 | 85.84% | 105.39% | 137.30% | 104.01% | 104.93% |
| BAAB | 1/8 | 87.36% | 106.33% | 123.11% | 105.78% | 105.68% |
| all | 4/16 | 85.84% | 105.66% | 137.30% | 104.86% | 105.38% |

The 32 full passes took 5.199 seconds in aggregate and the 32 cutoff passes took 5.452 seconds. This proximity check is exploratory. It uses the same inputs and implementation. Neither order supplies a new population of tasks.

## What can be proved about cost

Assume a fixed positive cost R per child prediction and nonnegative fixed cost C per child call. Suppress the common parent work and any difference in decision overhead. Intersect the pairwise affine inequalities for the seven output-equivalent alternatives. Only batch1 and initial attain the minimum for any nonnegative C/R. They tie at 44/57, since their child costs are 331R + 79C and 375R + 22C. Below that ratio batch1 is cheapest and above it initial is cheapest. Against full alone the corresponding cutoff is 59/50. Neither threshold is a universal machine constant.

The initial policy also minimizes worst-case prediction and call counts simultaneously in a restricted model. Fix the parent responses. Assume the application learns child predictions only by requesting them, keeps file order, cannot pool files and must be exact for every possible child sequence. On each initially feasible file, a sequence can place p[0] + 1 outputs on class 0 and p[2] + 1 on class 2, assigning any rest to class 1. This sequence requires the complete child response. Changing any unqueried output either changes that response or changes the switch decision. Thus an exact consumer must read all n positions on some sequence and use at least one call on that file. These cases are simultaneously possible across files in this model. On initially infeasible files, zero child calls suffice. Initial attains the resulting worst-case lower bounds of 22 calls and 375 rows on these parent outputs. An implementation with access to additional model-specific constraints could have a different bound. The proof concerns worst-case counts. Wall time still depends on the implementation and host.

## Reproduction

Keep [the previous study](../v10b_version_net/README.md) and its pinned siblings in place. The standard-library checks use the retained public summaries and observations. They cover 66,429 pairs of prediction sequences up to length five per decision rule, the small-domain worst case through length four, schedule balance, cost regions and timing readback. Run in this directory with Python 3.11 or newer.

~~~sh
python3 -B test_cost.py
python3 -B check_cost.py | cmp - summary.json
python3 -B detail.py | cmp - detail.json
~~~

For a fresh execution use the public Git source and dependencies specified by the previous study. The captured process used Python 3.12.16. A run with no output argument verifies the sources, arms and timer equivalence during setup. Use fresh paths for new timings.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B measure_cost.py --repo "$REPO"
work=$(mktemp -d)
python3 -B measure_cost.py --repo "$REPO" --out "$work/trial"
python3 -B check_cost.py "$work/trial"
python3 -B proximity.py --repo "$REPO" --out "$work/trial/proximity.json"
python3 -B detail.py "$work/trial"
~~~

[First](sample/first.json) and [reverse](sample/reverse.json) each store direct and segmented arrays in rotation order per arm. The first two values are wall and CPU nanoseconds. A segmented row adds six parent durations, six child durations, decision, output and outer residual. [Summary](summary.json) metrics list median nanoseconds, median ratio in parts per million, faster pairs, minimum and maximum ratios. The tracer ratio compares each observed arm to itself under direct timing. [Detail](detail.json) uses per-phase medians and incorporates [adjacent raw observations](sample/proximity.json). All clocks are local. No network, ledger finality, GPU throughput, external service or economic return was timed.
