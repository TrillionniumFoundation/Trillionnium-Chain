# Early rejection for a fixed paired evaluation

A candidate needs a strictly positive improvement over a registered margin after call charges. It must also preserve aggregate accuracy on each registered group of old tasks. The calculator stops as soon as no remaining completion can pass both requirements. It always reads the full budget before accepting.

Everything here uses synthetic data. The calculator makes no network calls and has no effect on model selection, consensus, rewards or release permissions.

## Reproduce

Run these commands from this directory with Python 3.10 or later and the standard library.

```sh
python3 -B demo.py
python3 -B test_gate.py -v
```

The first command prints the enumeration. The second compares it to [observation.json](observation.json) and runs boundary tests. The calculator in [paired_gate.py](paired_gate.py) reads an immutable plan and asks a callback for one label per requested slot. The full-score reference in [demo.py](demo.py) reads all synthetic outcomes separately so that it can count skipped calls and check each decision.

## What to register before seeing outcomes

[plan.json](plan.json) is an example fixed contract. Its SHA-256 is recorded in the observation. An actual evaluation would need independent evidence that this contract and the task order were fixed before any outcomes were available. A file digest alone cannot show when that happened.

- Fix the exact baseline and candidate, the ordered task IDs and the allowed joint support for each slot. A support lists every possible outcome label, including allowed failures and timeouts when applicable.
- Each outcome is an array containing baseline correctness, candidate correctness, baseline calls and candidate calls, in that order. Correctness is binary. Calls are nonnegative integers.
- Assign each old task to one nonempty group. An empty group identifies a new task. Giving each old slot its own group implements individual protection. A shared group allows an old loss to be offset by an old gain in that same group.
- Set the fixed charge, required strict margin and call price in common score units as nonnegative rational numbers. Each is a numerator and a positive denominator. All totals use the original fixed budget. A mean margin must first be multiplied by the full task count.

A callback returns an allowed label for the requested ID. A missing or invalid observed label raises an error. Never treat an error as a passing observation. Unrequested rows are never validated or scored by the gate.

## Target decision

For pair \(i\), write \(r_i\) for candidate correctness minus baseline correctness and \(c_i\) for candidate calls minus baseline calls. Let \(p\) be the call price, \(F\) the fixed charge and \(m\) the margin. Let \(I_g\) contain the slots belonging to old group \(g\). The full decision accepts exactly when

\[
S_N=-F+\sum_{i=1}^N (r_i-pc_i)>m,
\qquad \sum_{i\in I_g} r_i\geq 0 \quad\text{for every old group }g.
\]

A tie fails the strict net requirement. Ties are allowed on the old groups. Call savings cannot pay for a raw accuracy loss in a protected group. The evaluation workload separately counts baseline **plus** candidate calls on read pairs. Skipping a pair does not turn it into a free serving observation.

## Why rejection preserves the full passing set

Assume finite registered supports, additive costs, disjoint groups and a fixed conceptual full trace whose paired outcomes are unaffected by stopping. No probabilistic independence is required for the pathwise safety statement.

After \(k\) observations, let \(S_k\) denote the realized partial total including the fixed charge once. Let \(R_g\) be the realized raw change in each old group. For the unobserved part of each group, tabulate the greatest remaining net contribution \(T_{k,g}(d)\) with exact remaining raw change \(d\). An empty suffix has only \(T(0)=0\). Missing entries are infeasible. For new tasks use one unprotected group and index all raw changes by zero.

Build the table backwards. Adding one slot to a suffix transforms each entry with raw change \(d\) and value \(v\) into one entry per allowed joint outcome \((r,c)\), at raw index \(d+r\) and value \(v+r-pc\). For the unprotected group keep the index at zero. At each index retain the maximum. By induction every retained value is attainable within the registered product of supports, and every other completion at the same index has no higher value. Other groups' tables remain unchanged.

The best possible full total consistent with old-task retention is

\[
U_k = S_k + \sum_g \max_{d\, :\, R_g+d\geq0} T_{k,g}(d).
\]

The unprotected group has no raw constraint. If a protected group has no permissible entry, reject for retention. Otherwise reject for net gain when \(U_k\le m\). These two tests exclude every passing completion. If neither test succeeds, the maximizing choices can be combined across disjoint groups and give a passing completion within the registered product. Thus this is the earliest justified rejection using exactly that support information. If some combinations are physically impossible, a conservative product remains safe but can delay rejection. Omitting feasible outcomes can invalidate the guarantee.

At \(k=N\) the future contribution is zero and the two tests reduce to the original full decision. Earlier rejection never removes a passing trace. The only acceptance occurs after all slots, so early evaluation never admits a failing trace. The implementation uses exact fractions throughout.

For \(N\) binary pairs and at most \(K\) allowed outcomes per slot, each suffix has at most \(2N+1\) raw indices per affected group. The implementation uses at most \(O(KN^2)\) arithmetic operations for setup and \(O(N^2)\) stored entries including copied group maps. These bounds exclude rational bit complexity. Reuse the tables only for the same fixed plan.

## Synthetic results

The fixture has six paired slots. The two unprotected slots have four outcomes each. Each of four protected slots has three. Enumeration counts each of the \(4^2\,3^4=1,296\) complete traces once. An independent reference uses integer eighths, scans every full trace and stores the best retention-feasible value for every prefix. It also checks that the callback never reads beyond the first sufficient rejection.

| Check | Result |
|---|---:|
| Distinct prefixes, including empty and full | 1,937 |
| Prefix upper-bound mismatches | 0 |
| Full pass/fail mismatches | 0 |
| Passes | 104 |
| Early rejections | 1,083 |
| Pairs read with stopping / all pairs | 4,299 / 7,776 |
| Simulated calls with stopping / all calls | 16,612 / 35,208 |

In the `cost_and_retention` example the prefix net is \(3/8\) after three pairs, above the required \(1/8\). The first old group has lost a point. Repair requires a remaining outcome costing \(1/2\) net, and the other old group can contribute at most zero while retaining its accuracy. The best permissible total is \(-1/8\). Stopping consumes 12 of 24 simulated calls. The `accepted` example also needs a repair and correctly reaches the end.

## Limits

The 52.82% reduction is a count under uniform enumeration of this fixture. It gives no measured latency, CPU, energy, population benefit or production saving. The independently enumerated reference itself consumes all synthetic records.

A pooled tail-risk constraint such as CVaR, a quantile, a confidence interval, a shared call budget or overlapping old-task groups needs a different sufficient state or a separately proved upper bound. Per-slot tail estimates cannot simply be summed. The result covers the declared additive rule only.

The gate does not resolve holdout leakage, candidate selection bias, reused test data, optional inference across attempts or population uncertainty. Prefix decisions may themselves expose information. External evaluation needs isolated tasks, controls on repeated queries and a separate statistical plan. If a study requires full diagnostic outputs or accounting for every candidate, keep that obligation even when the final strict comparison is already decided.
