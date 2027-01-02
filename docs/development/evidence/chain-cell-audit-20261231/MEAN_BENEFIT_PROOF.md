# Frozen-window mean net benefit: derivation and executed comparison

This new research calculation reports an explicit lower bound on mean net gain.
It complements the existing V3 conditional-mean e-process. It changes no signed
evaluation policy, storage schema, risk ledger, selection rule or reward path.

## Existing source and why the statements differ

The audited integration snapshot is PR #1120 at
`f47dd87a23cb8ab9793c5afcb94f21e2d468a70f`, still an open draft based on
`fix/chain-owned-paired-readback-v12-20261227`, not main. Its
`formal/pon-nakamoto-v1/evaluation.py` uses an exact one-sided sign statistic,
at least twenty source groups, four-comparison correction, and a positive
sample macro gain. The function explicitly calls its score exploratory.

A sign test concerns the probability of a positive difference conditional on
nonzero differences. Adding a positive observed mean does not turn it into a
test that the population mean is positive. This is a statement limitation,
not an observed payment bypass. The current V3 ledger already provides a
different, valid conditional-mean test using predictable bounded bets, exact
mixture capital, prospective cluster intents, complete-cost intervals and
candidate alpha allocation. It correctly refuses the counterexample below.

## Exact counterexample to a population-mean interpretation of the sign gate

Let independent source-group improvements have distribution

\[
 D=\begin{cases}1/1000 & \text{with probability }9/10,\\
 -1 & \text{with probability }1/10.\end{cases}
 \qquad E[D]=-991/10000=-0.0991.
\]

Use twenty groups of one thousand binary outcomes, all within the existing
32,768-row bound. In a positive group, the candidate corrects one of the
reference's mistakes and retains the other 999 decisions. In a negative group
it loses all one thousand formerly correct decisions. Twenty positive groups
give sample mean 0.001 and sign-tail probability `2^-20`; the actual retained
assessor returns `cluster_gate=true`. Any negative group makes the sample
mean negative, so the exact probability of passing under this negative-mean
distribution is

\[
 (9/10)^{20}=0.12157665459056928801.
\]

This exceeds both the nominal per-comparison 0.0125 and the overall 0.05.
There is no contradiction with the sign-test theorem: its directional null
is false in this example. The failure is interpreting that theorem as a mean
gain guarantee.

## A mean bound including complete cost

For one complete cluster, let parent/candidate losses lie in `[0,1]` and both
complete costs in `[0,C]`, under a frozen common unit and cost weight `rho>=0`.
Define actual net gain

\[
 D_i=L_{p,i}-L_{c,i}-\rho(C_{c,i}-C_{p,i}),\qquad
 s=1+\rho C,\quad D_i\in[-s,s].
\]

Supplied enclosing intervals produce a conservative observed lower gain

\[
 \ell_i=L_{p,i}^{lo}-L_{c,i}^{hi}
       -\rho(C_{c,i}^{hi}-C_{p,i}^{lo})\le D_i.
\]

Unknown cost can use its entire enclosing interval `[0,C]`. It cannot be
silently represented by zero. The code verifies numeric enclosure, not the
physical authenticity or completeness of a caller's interval. If interval
coverage is itself probabilistic, its failure probability needs a separate
allocation; the theorem here assumes true enclosing intervals.
The cap must be a valid bound on actual complete cost, for example from a
verified execution budget. Clipping an actual cost above the cap does not
preserve the original net-benefit estimand. An unknown cost is enclosed by
`[0,C]` only when that bound is valid.

Let `n` and cluster membership be fixed before revealing outcomes. Independent
bounded cluster observations suffice. More generally, set
`mu_i=E[D_i | F_(i-1)]` under a valid sequential sampling filtration. Hoeffding's
lemma for a variable in `[-s,s]` gives

\[
 E[\exp(\lambda(D_i-\mu_i))\mid F_{i-1}]
 \le \exp(\lambda^2s^2/2).
\]

Iteration, Markov's inequality and optimizing `lambda` imply

\[
 P\left(\overline\ell_n-\frac1n\sum_i\mu_i\ge r\right)
 \le \exp\left(-\frac{nr^2}{2s^2}\right).
\]

Thus with error at most `a`, a lower bound is

\[
 \underline\mu_n=\max\left\{-s,\overline\ell_n
       -s\sqrt{\frac{2\log(1/a)}{n}}\right\}.
\]

Under a stationary iid cluster law this bounds its population mean. In the
general adapted case it bounds the average predictable means of the sampled
prefix. It is not a guarantee about future drift or omitted clusters. Accept
the numerical mean condition only when this lower bound strictly exceeds the
precommitted required gain.

## Candidate and observation-time risk accounting

For candidate ordinal `j>=1`, look ordinal `t>=1`, and at most `K` declared
comparisons at each look, use

\[
 a_{j,t,k}=\frac{\alpha}{Kj(j+1)t(t+1)}.
\]

Since `sum_(j>=1)1/[j(j+1)]=1` and likewise for `t`, a union bound over all
declared candidates, looks and comparisons is at most `alpha`. With finite
maximum ordinals the spent total is smaller. Each look's sample size must be
frozen or the look family must enumerate all possible queried horizons before
outcomes. A caller cannot inspect arbitrary prefixes and retrospectively call
the favorable one "look 1". If new candidates adapt to previous outcomes,
their new sampling must satisfy the conditional bound after the candidate is
fixed. Looking at a report does not grant a new alpha allocation.

The function records the complete numerical plan, an explicit equal-cluster
estimand, all declared `(reference,candidate)` comparisons, the ordered
prospective cluster roster and their exact plan digest. It binds the actual
loss/cost intervals with a separate observation digest and requires the
observed roster to match the plan. A zero cost weight is explicitly marked
`quality_only=true`. Identity binding does not authenticate original members,
freeze time or true independence.

The function records a pinned risk-allocation identity and its ordinals but
has no persistent owner and returns `risk_budget_consumed=false`. Integrating
it requires the existing durable risk owner to allocate disjoint error mass.
It must not spend the V3 ledger's already allocated alpha a second time.
Using both V3 and this bound as alternative acceptance rules without splitting
their global allocation is outside the proved rule.

## Conservative arithmetic

All observations, costs, gain means and budgets use exact fractions. For
`x>=1`, reduce `x=2^k y`, `1<=y<=2`. With `z=(y-1)/(y+1)<=1/3`,

\[
 \log y=2\sum_{r=0}^{J-1}\frac{z^{2r+1}}{2r+1}+R_J,
 \quad 0\le R_J\le\frac{2z^{2J+1}}{(2J+1)(1-z^2)}.
\]

The implementation uses twenty terms and adds this upper remainder, also for
`log 2`. It then rounds the square root upward to the smallest multiple of
`10^-12`, with integer square-root arithmetic. Consequently the reported
radius is at least the mathematical Hoeffding radius. Near a boundary, numeric
approximation can refuse an otherwise positive result but cannot admit one
by understating its uncertainty.

## Actual executed checks

The probe imports the actual retained `evaluation.py`, `contract_wire.py`, its
four unchanged JSON configurations, and `scripts/dev_clustered_usefulness.py`.
Every executed upstream byte string was read at the fixed source above; their
SHA-256 values are in `mean_benefit_probe.json`.

| Controlled case | Legacy directional gate | Existing V3 | New mean lower bound |
| --- | --- | --- | --- |
| Twenty gains of 0.001 | Pass | Exhausted without crossing | -0.758494634333; refuse |
| Twenty gains of 1 | Not needed for this control | All four strata cross | 0.240505365667; pass |
| Gain 1 and extra complete cost 1 | Not a full-cost legacy claim | Exhausted without crossing | -1.518989268665; refuse |

The new default has `alpha=1/20`, `K=4`, `j=t=1`, hence per-test `1/320`.
V3 follows its own original allocation and intersection-union semantics;
it runs four frozen source/category cells with twenty complete SQLite
transactions per cell. These are different research acceptance rules, not a
power comparison at equal risk allocations.

Fourteen unit tests passed. They independently check exact risk telescoping,
high-precision Decimal logarithms, integer square-root bracketing, all possible
counts in nine zero-mean binomial families, unknown-cost enclosure, fixed
horizon, complete comparison/cluster rosters, changed plan/observation digests,
duplicate clusters, and strict rational inputs. The exact enumeration
is a finite calibration check; the theorem supplies the general bound.

No model was trained or installed and no user trajectory or payment was used.
The completed increment is a tested numerical lower-bound calculation plus
an exact boundary demonstration. Prospective sampling, authentic ownership,
complete physical costs and integration with the original risk owner remain
separate implementation obligations.
