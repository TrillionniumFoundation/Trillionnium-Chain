# Early rejection with paired outcomes and pooled tail loss

This calculator rejects a fixed candidate when every completion of an ordered evaluation fails. Acceptance always requires the full evaluation. All data, labels, coefficients and call counts in the example are synthetic.

## Reproduce

Run in this directory using Python 3.10 or later and the standard library.

```sh
python3 -B demo.py > replay.json
cmp replay.json observation.json
python3 -B test_tail_gate.py -v
```

[tail_gate.py](tail_gate.py) implements the decision rule. [demo.py](demo.py) constructs the plan, scores complete paths independently by sorting, and compares the result at every prefix. [test_tail_gate.py](test_tail_gate.py) runs the enumeration and boundary tests. The observation contains counts and a few synthetic witnesses.

## Fixed contract

Before observing outcomes, fix the baseline, trial, task order, masses, joint supports, old groups, costs and thresholds. For each slot \(i\), assign integer mass \(w_i>0\) and a finite set of joint labels. Each label gives integer losses \(B_i,C_i\) and nonnegative integer call counts \(n_{B,i},n_{C,i}\) for the two methods. Loss may be negative. A common change of units can encode rational losses. All coefficients are exact fractions. The callback in `Gate(plan).run(read, cap)` returns a zero-based index into the requested slot's joint support. Invalid observed labels raise errors. Include all allowed failures and timeouts in the protocol.

Each slot belongs to at most one protected group. An empty group name means no constraint. Group \(g\) requires \(\sum_{i\in g}w_i(B_i-C_i)\ge0\), so extra call savings cannot compensate for worsened raw loss there. A separate group for each old task gives individual protection.

Write \(W=\sum_iw_i\). Use the upper tail of **loss**, with mass fraction \(0<\alpha\le1\). Sort the pooled losses in descending order and take exactly \(\alpha W\) mass, splitting the cutoff atom as needed. Let \(R(X)\) be the average over this tail. Equal cutoff values contribute identically in any order. For masses \(1,2,2\) at losses \(9,4,0\) with \(\alpha=1/2\), the tail includes \(1.5\) units at loss 4 and its mean is 6.

Require strict gain \(G>m\) and all protected groups. For risk weight \(\beta\), per-call price \(p\), fixed charge \(F\) and margin \(m\), all nonnegative, define

\[
G=\frac1W\sum_i w_i[B_i-C_i-p(n_{C,i}-n_{B,i})]
   +\beta[R(B)-R(C)]-F .
\]

Mass controls the deployment metric. Evaluation work separately counts \(n_{B,i}+n_{C,i}\) once per read slot. The fixed fee occurs once. The denominator and full budget never shrink when a prefix fails.

**Why pooled scoring matters.** Take equal masses, baseline losses \((2,2)\), trial losses \((0,3)\), \(\alpha=1/2,\ \beta=1\), no fees, zero margin. Mean gain is \(1/2\). The pooled tail change is \(2-3=-1\), giving \(-1/2\) and rejection. Averaging the two single-slot tail changes yields \(1/2\), giving \(+1\) and an incorrect pass.

## Exact suffix bound

Constrain observed slots to their actual label. Leave the remaining slots at their registered joint supports. Write \(\Omega\) for this product and \(H\subseteq\Omega\) for completions satisfying every protected group. Maximize each group's raw sum to test feasibility. Because slots belong to disjoint groups, the groupwise maxima are jointly attainable in the product. An empty \(H\) permits immediate rejection.

For any finite loss sequence define

\[
V_X(t)=t+\frac1{\alpha W}\sum_i w_i(X_i-t)_+ .
\]

The left and right slopes are \(1-M_{\ge t}/(\alpha W)\) and \(1-M_{>t}/(\alpha W)\), where \(M\) counts mass. This convex function is minimized when \(M_{>t}\le\alpha W\le M_{\ge t}\). At such a threshold its value is the sum of strictly larger losses weighted by mass, plus the missing tail mass times \(t\), all divided by \(\alpha W\). This equals \(R(X)\). A minimizing threshold is always available among the observed losses, including in a tie or when \(\alpha=1\).

Let \(T_{bc}(x)\) replace \(R(B),R(C)\) in \(G(x)\) by \(V_B(b),V_C(c)\). Enumerate \(b,c\) over the respective unions of registered loss values. The best feasible completion is

\[
U=\max_{b,c}\ \max_{\substack{x\in H\\
        M_{B>b}\le\alpha W,\ M_{B<b}\le(1-\alpha)W}} T_{bc}(x).
\]

The two mass constraints force \(b\) to minimize the baseline expression. The maximum over \(c\) implements the negative trial tail term. Each completion admits these choices, and each retained threshold pair gives a value no greater than its completion's actual gain. This proves equality. Maximizing both thresholds without the baseline mass conditions generally overstates gain.

For each threshold pair, start at \(\beta(b-c)-F\). Each joint label adds

\[
\frac{w_i}{W}\left[B_i-C_i-p(n_{C,i}-n_{B,i})
+\frac{\beta}{\alpha}\{(B_i-b)_+-(C_i-c)_+\}\right].
\]

The two rolling maps index accumulated mass strictly above and below \(b\), and one raw change per old group. Discard impossible mass counts and retain only the maximum accumulated value for each key. Suffix transitions depend only on that key and the chosen joint label. Induction therefore preserves the best attainable value at each key. After all slots discard negative old-group totals. The implementation scales to integer arithmetic internally.

## Space limit and decision guarantee

A cap \(M\) applies to **each** map. If a new key would exceed it, abandon the partial search and recompute a conservative bound over all completions. The zero cap directly requests this bound.

\[
U=\max_c\max_{x\in H}\min_b T_{bc}(x)
\ \le\ \max_c\min_b\max_{x\in\Omega}T_{bc}(x)=\bar U .
\]

For any fixed \(b\), a minimum cannot exceed the value there. Enlarging \(H\) to \(\Omega\) can only increase the maximum. At fixed thresholds the last maximum separates into one maximum per slot over paired labels. This preserves within-slot correlation. At full length a feasible product contains one path, and the bound is exact.

Reject when retention is impossible or the applicable upper bound is at most \(m\). No passing completion can then exist. At full length the decision equals the original strict comparison, so stopping preserves the full passing set. The exact mode also rejects at the first impossible prefix within the registered product. Correlation across slots may make some product completions unattainable. A conservative product can delay rejection but remains safe if it contains every feasible path. Missing possible outcomes, changing future outcomes in response to stopping, and modifying the contract after observation break the argument.

For \(n\) slots, at most \(k\) labels each, \(g\) protected groups, \(b_*,c_*\) distinct threshold counts, the additional space beyond the plan is \(O(n+b_*+c_*+M(g+1))\). One prefix costs \(O(b_*c_*nk(M+1)(g+1))\) arithmetic and expected map operations, excluding integer bit lengths. A run checks at most \(n+1\) prefixes. Reference enumeration in the demo uses separate test-only storage. The cap limits map sizes, not elapsed time.

## Synthetic checks

The six-slot plan has mass 9, \(\alpha=3/10\), \(\beta=1/2\), \(p=1/8\), \(F=m=1/16\). Each of 729 complete label sequences has equal weight in this enumeration. There are 1,093 distinct prefixes. The independent reference expands masses, sorts both loss arrays, computes a fractional last atom and records the best feasible score for every prefix.

| Check | Cap 512 | Cap 1 |
|---|---:|---:|
| Peak entries in one map | 266 | 1 |
| Prefixes using the relaxation | 0 | 219 |
| Strictly loose bounds | 0 | 20 |
| Unsafe bounds or incorrect decisions | 0 | 0 |
| Full passes | 177 | 177 |
| Early rejections | 378 | 378 |
| Pairs read out of 4,374 | 3,474 | 3,582 |
| Simulated calls out of 20,412 | 16,749 | 17,244 |

The exact upper bound at label prefix \((2,1)\) equals \(1/16\), so the strict rule rejects. The one-entry relaxation yields \(17/144\) and continues. Three full paths tie the margin and fail. A separate 48-slot stress check compares just three fixed paths to full scoring. It does not enumerate that product.

These counts show behavior on this fixture only. They establish no measured latency or actual savings. This calculation provides no guarantee about population effects, candidate selection, holdout reuse or leakage from repeated prefix decisions. It cannot replace required full diagnostics or statistical controls.
