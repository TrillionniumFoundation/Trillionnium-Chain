# Conditional renewal progress and residual-resource composition v1

## Result and exact scope

This note fills the mathematical resource/progress interface in
[Native execution, Sections 4–5](NATIVE_EXECUTION_CERTIFICATE_V1.md). It proves
an explicit all-time sufficient bound for the **paid** pacer process, including
the initial propagation/production window. It retains the residual-state
potential from [the resource-tail contract](STATEFUL_RESOURCE_TAIL_V1.md).
The two processes need not be independent. The result remains conditional on
the stated complete-delivery, original-law moment, resource and native-identity
premises. No native parameter or qualification flag changes.

The source context inspected for this continuation is
`9677fd9e5ace9b533ae5e026f7563248e0e71157`. The existing current-source contract
continues to declare 13 open obligations and 18 unknown environment parameters.
This new component supplies a calculable sufficient subcondition for
`honest-progress-tail` and its composition with `adversarial-credit-tail`.
Actual source-to-model and physical parameter acceptance remain separate.

The complete-delivery side already has a
[service and queue contract](../../docs/development/specs/pon/COMPLETE_DELIVERY_SERVICE_BOUND_V1.md).
That contract distinguishes a lower service guarantee from a configured resource
spending cap and preserves offered identities, initial debt, FIFO/prefix
completion, shared resources and original deadlines. Its latency can enter the
present result only after its native premises have been established.

## 1. Processes, the initial window, and paid selection lag

Fix an almost surely finite stopping cut `tau` of one joint filtration. The filtration contains the
measured honest, adversarial, network, scheduler and clock history, with retained
quantum state treated as in the resource-tail contract. Parameters below are
fixed in advance or measurable at `tau`. Let `t` denote elapsed physical/model
time since that cut, with all events ordered by the same causal cuts.

The execution inherits the locally finite causal total order from
[Native execution, Section 2](NATIVE_EXECUTION_CERTIFICATE_V1.md): every bounded
physical interval contains finitely many events, including their ordered
same-timestamp subevents. Probability crossings use this countable causal-cut
index, augmented by the countable deadline cuts below, as in the resource-tail
contract. This excludes accumulation of infinitely many pacers in bounded time
and supplies the countable index for the crossing inequality.

Write `L=Delta_pub+Gamma`. Complete delivery includes all original dependencies,
queueing, validation, state and eligibility work. `Gamma` starts at the final
parent binding; starting its clock at proof completion would omit old-parent
work. The first selected honest pacer is strictly after `tau+L`; each later
pacer is strictly more than `L` after its predecessor. Thus, with `T_0=0`,

\[
T_k=T_{k-1}+L+E_k,\qquad E_k>0.\tag{1}
\]

This equation includes the initial `L`; the first completion is `L+E_1`.
It is not a renewal reset of the adversary's work or state.

Here `T_k` is relative time. Write `S_0=tau` and let `S_k` be the absolute
completion cut with physical time `t_tau+T_k`. Let `D_k` be the cut after all
events at the absolute deadline `t_tau+T_(k-1)+L`. The pacers use the adapted
greedy selection rule of the native execution contract; `S_k` and `D_k` must
be stopping cuts of the joint filtration, with `S_(k-1)<=D_k<S_k`. In (4) and
the proof below, `F_(T_(k-1)+L)` abbreviates the original filtration `F_(D_k)`,
and `F_(T_(k-1))` abbreviates `F_(S_(k-1))`. The conditioning `F_tau` always
refers to the original start cut. All parameters are frozen at that cut.

Let `N(c)` count selected pacers completed at causal cut `c`, and let `w_k`
be their native required-work weights. The paid increment from the latest
execution contract is

\[
g_k=[w_k-s_H]_+,\qquad J_g(c)=\sum_{k\le N(c)}g_k.\tag{2}
\]

Assume a justified lower bound `g_k >= g > 0`. A sufficient choice is
`g=[w_min-s_H]_+` when `w_min>s_H`. A zero result supplies no positive progress
for this theorem. Replacing `g` by raw work `w_min` would drop the parent
selection deficit at every pacer.

The later-window native mapping has deficit

\[
d=K_b-B_0-B_H-w_{\max}-\max(s_H,s_V),\tag{3}
\]

or any `tau`-measurable lower bound on that quantity. Here `B_H` is a
`tau`-measurable upper envelope for the native contract's `H_init`: the total
weight of **all new honest `b`-free ready blocks** in `(tau,s]`, where `s` is
the cut after all events at physical time `t_tau+L`. The envelope therefore
covers the entire initial propagation/production window, including ready
bursts and the last same-timestamp completion at `s`. Its whole-execution
failure probability belongs to the operational error budget. A later native
failure on the mapped operational event entails a cut with `A(c)-J_g(c)>=d`,
where `A` counts all-branch distinct new ready credit under the same identity
and timing convention as the resource process.

Only `d>0` is useful. For `d<=0` the interface returns the trivial probability
bound one. Early observations before complete anchor delivery retain the
separate early-window obligation of the execution contract.

## 2. A conditional renewal-progress theorem

Assume constants `lambda>0` and `0<eta<lambda` such that each post-dead-period
waiting time satisfies

\[
\mathbb E[e^{\eta E_k}\mid\mathcal F_{T_{k-1}+L}]
\le\frac{\lambda}{\lambda-\eta}.\tag{4}
\]

The statement is under the original probability law and at the specified
stopping cuts. A Poisson ready process with rate `lambda` in this joint
filtration satisfies it. More generally a conditional waiting-time tail
`Pr(E_k>x | F_(T_(k-1)+L)) <= exp(-lambda x)` suffices: integrate the tail in
`E exp(eta E)=1+integral_0^infinity eta exp(eta x) Pr(E>x) dx`.
Neither independence from the credit process nor independent waiting times
are required. A sampled mean arrival rate or the configured target spacing
does not establish (4).

Choose a desired pacer rate `nu>0` satisfying

\[
m_H=\exp\{\eta(L-1/\nu)\}\,
       \frac{\lambda}{\lambda-\eta}\le1.\tag{5}
\]

**Theorem 1.** For any deterministic or `tau`-measurable `b>=0`,

\[
\Pr\left[\exists k\ge1:\ T_k-k/\nu\ge b
             \mid\mathcal F_\tau\right]\le e^{-\eta b}.\tag{6}
\]

Outside that event, at every finite causal cut of elapsed time `t`,

\[
J_g(c)\ge g\max\{0,\nu(t-b)-1\}.\tag{7}
\]

**Proof.** At completion cuts define `Z_k=exp(eta(T_k-k/nu))`, with `Z_0=1`.
Apply (4) at the end of the next dead period and then the tower property back
to `F_(T_(k-1))`. Equations (1) and (5) give
`E[Z_k | F_(T_(k-1))] <= Z_(k-1)`. Thus `Z` is a nonnegative
supermartingale in the sampled joint filtration. Stop at its first value at
least `exp(eta b)` or at deterministic index `n`. The bounded stopping
inequality and Markov's inequality give (6) up to index `n`; increasing `n`
gives the stated countable-horizon bound.

On the complementary event, put `n=N(c)`. The next completion has not yet
occurred at cut `c`; hence `t<=T_(n+1)`, including a cut at the same physical
timestamp but before its completion event. Since
`T_(n+1)<(n+1)/nu+b`, it follows that
`n>nu(t-b)-1`. Nonnegativity of `n` and `g_k>=g` prove (7), with a conservative
nonstrict inequality. The negative affine expression in the initial interval
is never counted as negative honest work. QED.

The moment premise guarantees finite waits almost surely; a process with an
unbounded positive probability of permanent loss does not satisfy it. If (4)
is offered only on a future operational event, it cannot simply be used after
conditioning on that event. One must instead construct a dominating or stopped
process with this moment bound under the original law and pay for its failure
to cover the native process. That construction is an additional premise.

### Feasible rate and latency

For positive exponential waiting times, a positive `eta` satisfying (5)
exists exactly when

\[
\nu<\frac{\lambda}{1+\lambda L}.\tag{8}
\]

Indeed, the logarithm in (5) is zero at `eta=0`, has derivative
`L-1/nu+1/lambda` there, and is strictly convex on `(0,lambda)` with derivative
`L-1/nu+1/(lambda-eta)`. A negative initial derivative gives a nonempty
admissible interval. A nonnegative initial derivative makes every positive
value inadmissible. The denominator in (8) prices both the initial/dead period
and every subsequent one; raw ready-block rate `lambda` cannot be substituted
for paid chain progress.

## 3. Composition with the residual-state resource process

Assume a nonnegative supermartingale `M_c` under the same original law,
at all relevant causal cuts, such that

\[
M_c\ge\exp\{\theta A(c)-Q(c)\},\quad
M_\tau\le V_\tau<\infty,\quad\theta>0.\tag{9}
\]

Here `Q=kappa dot R` is the priced, nonnegative cumulative new resource.
`V_tau` retains the actual completed inventory, partial/coherent progress and
correlated help according to the existing accounting convention. It is not
reset to one at a confirmation, restart, epoch change or new experiment.
Distinct-output timing must match the ready process in (3).

Suppose the declared environment provides, at all analyzed cuts,

\[
Q(c)\le\beta+\rho t,\qquad
\rho\le\theta g\nu,\quad \beta,\rho\ge0.\tag{10}
\]

This is a **priced new-resource upper envelope**, different from the minimum
honest service guarantee used to establish (4). Let `epsilon_env` bound
failure of (10), and let `epsilon_op` bound failure of the native mapping's
complete set of operational contracts. All error budgets are conditional on
the same start and cover the full declared execution.

**Theorem 2.** Under these premises, the later native failure probability is
at most

\[
\min\left\{1,\ \epsilon_{\rm op}+\epsilon_{\rm env}
 +e^{-\eta b}
 +V_\tau\exp[-\theta d+\beta+\theta g(\nu b+1)]\right\}.
\tag{11}
\]

**Proof.** On the resource-envelope and renewal-progress events, (7)–(10)
give, at every analyzed cut,

\[
Q(c)-\theta J_g(c)
\le\beta+\theta g(\nu b+1)+(\rho-\theta g\nu)t
\le\beta+\theta g(\nu b+1).\tag{12}
\]

Using the unclipped affine lower bound in this algebra remains conservative
when it is negative. At a crossing `A-J_g>=d`, (12) gives
`theta A-Q >= theta d-beta-theta g(nu b+1)`. Apply the nonnegative
supermartingale crossing inequality to (9) under the original law. The crossing
probability is at most the last term of (11). Union it with the two envelope
failures and (6), then clip at one. No product of separate supermartingales
or independence assumption is used. In particular, the law of `M` is never
changed by conditioning on future successful delivery. QED.

A usable rate choice requires

\[
\frac{\rho}{\theta}
   <g\frac{\lambda}{1+\lambda L}.\tag{13}
\]

This is sufficient feasibility of this particular bridge, not a universal
necessity for protocol security. Failure to satisfy it means this bound
cannot establish the desired conclusion. It is not proof of a network attack.
The quantum case still requires the actual operator/resource theorem yielding
(9). A scalar query count or a generic square-root speedup does not supply it.

### Choosing the buffer before observing the future

Let `a=theta g nu>0` and
`C=V_tau exp(-theta d+beta+theta g)>0`. The two buffer-dependent terms are
`f(b)=exp(-eta b)+C exp(a b)` on `b>=0`. They have the unique constrained
minimum

\[
b_* = \max\left\{0,\frac{\log(\eta/(aC))}{a+\eta}\right\}.\tag{14}
\]

For `C<eta/a`, the un-clipped minimum is

\[
\frac{a+\eta}{a}
 \left(\frac{aC}{\eta}\right)^{\eta/(a+\eta)}.\tag{15}
\]

For `C>=eta/a` it is `1+C`, so the clipped probability bound is one.
This follows by differentiating the strictly convex positive function `f`;
at the boundary `C=eta/a` the optimum is exactly zero. The initial gap and
all coefficients must be known at `tau` when choosing this buffer. Selecting
them after observing a favorable future trace requires a separate selection
budget or simultaneous construction.

Different confirmation starts need their own valid conditional premises and
residual values. A lifetime result can sum conditional error budgets over a
declared countable start family when the sum is finite. An infinite horizon
for one start does not give free infinitely many starts.

## 4. Parameter illustration and what current source does not supply

Consider a hypothetical normalized research instance with
`lambda=0.1/s`, `L=0.5s`, `nu=0.08/s`, `eta=0.03/s`, `g=1`,
`theta=log(2)`, `rho=0.02/s`, `beta=0`, and `V_tau=1`.
These are chosen inputs, not measurements or current Node settings.

The renewal factor is `(10/7) exp(-9/25)<1`: the cubic Taylor lower bound
`1+x+x^2/2+x^3/6` at `x=9/25` already exceeds `10/7`.
Also `rho<theta g nu`, since `log(2)>=1/2` gives a right side at least `0.04`.
For zero additional operational/environment error, (14) yields:

| Normalized deficit d | Buffer b, seconds | Conditional bound (11) |
| ---: | ---: | ---: |
| 6 | 33.3688 | 0.566304 |
| 32 | 244.2693 | 0.00101219 |
| 64 | 503.8392 | 4.20115e-7 |
| 96 | 763.4091 | 1.74371e-10 |

The values are decimal evaluations of the stated exact formulas. The buffer
is an analysis parameter trading lower-tail and resource-tail error; it is
not an added protocol waiting rule. The table has no claim of optimal native
confirmations, elapsed finality, or measured security.

Current `config/pon/devnet-v1.json` sets ten-second target spacing and six
successors plus the work threshold. Those settings do not establish a
conditional honest rate, a paid `g`, or a whole-path `L`. The actual
`required_work(target)` rejects zero target and assigns
`floor(2^256/(T+1))`. Over its broad numerical domain `T>=1`, the available
upper bound is `2^255`, not the initial weight two. Substituting that broad
bound in (3) is generally vacuous for a small observed gap. A useful common
weight band needs a separately proved competitive-scope argument; the local
retarget clamp does not provide it.

The current moment, model-identity, inventory, selection-lag, latency, honest
rate and physical-resource parameters remain unqualified. In particular:

| Required input | Evidence needed before a native numerical application |
| --- | --- |
| `Delta_pub`, `Gamma` | Original offered cohort, all dependencies and owners, full validation/selection, production-parent interval, outages and lifetime failure budget |
| `lambda` or waiting-time mgf | Conditional lower-tail law after every relevant stopping cut under the joint filtration; successful-run mean is insufficient |
| `g`, `w_max`, `s_H`, `s_V` | Native score units and all relevant candidate/parent selection deficits across the competitive domain |
| `B0`, `BH`, `d` | Whole inventory, partial-state carry-in, initial-window bursts and native confirmation mapping |
| `theta`, `Q`, `V_tau` | Complete allowed-action resource proof including quantum/classical reuse, all branches, public help and real residual state |
| `beta`, `rho` | Physical new-resource envelope in the same priced units, without assigning each shared stage the full hardware budget |
| Error budgets | Joint whole-execution operational/cryptographic failures and any adaptive-start allocation |

## 5. Exact finite experiment

`pacer_resource_bridge_v1.py` is a standard-library mathematical experiment.
It does not import a miner, invoke the node, or transmit network traffic.
It uses a different, exactly rational **slotted** model to check the bridge
and the causal boundaries independently of decimal exponentials.

Given the **complete joint pre-slot history**, an eligible slot's pacer
indicator has conditional probability `p_H=1/4`, and every slot's credited
indicator has conditional probability `p_A=1/16`. Each pacer is followed by
`ell` dead slots, the initial state contains the same `ell` slots, and the
pacer indicator is zero in a dead slot. Thus `T_k=sum_i(ell+Geom(p_H))`.
Every adaptive coupling preserving these conditional marginals is allowed.
Its overlap probability ranges from zero to `1/16` and is chosen from the
full pre-slot history. These are history-conditional constraints; prescribing
only unconditional per-slot marginals would not imply the waiting-time or
resource premises. Credit is observed before the same-timestamp pacer completion, so an
intermediate crossing is counted even if later honest work reduces it.

With `z_H=9/8`, `z_A=2`, `a=ell+6` and `ell` in `{0,2,4}`,

\[
z_H^{\ell-a}\frac{p_H z_H}{1-(1-p_H)z_H}
=\frac{262144}{295245}<1,
\qquad (17/16)^a\le2.\tag{16}
\]

For a buffer `B=a b`, integer `b>=0`, and deficit `d>0`, the exact rational
instance of (11) is

\[
\min\{1,\ z_H^{-ab}+2^{-(d-b-1)}\}.\tag{17}
\]

The reference minimizes (17) over integer `b` from zero through `d-1`.
Larger buffers have a resource term at least one and cannot improve the clipped
bound. This discrete optimum is not claimed to be the continuous optimum.

The executed experiment reports:

- 36 exact finite-horizon Bellman calculations over **all adaptive couplings**
  of the declared marginals: three dead-period values, three horizons and four
  deficits. Every maximum is below its conditional infinite-horizon bound.
  Endpoints suffice because the one-step expectation is affine in overlap.
- Independent forward propagation of both fixed endpoint couplings; each is
  below the adaptive maximum and its probability mass is exactly one.
- An independent enumeration of all 912 deterministic endpoint policies in
  five smaller time/state instances. Forward probability propagation agrees
  exactly with each Bellman maximum; no Bellman routine or its transition
  builder is called by this enumerator.
- 1,912 independent renewal-marginal comparisons: timer/count propagation is
  compared with the separate negative-binomial identity
  `Pr(N(t)>=k)=Pr(Binomial(t-k*ell,p_H)>=k)`, with impossible cases zero.
- 2,566 accepted finite gap schedules and 161,112 before/after causal cuts
  satisfying the pathwise bridge. Another 701 schedules are outside the
  supplied envelope and are not counted as satisfying it. Coverage ends at
  each supplied schedule's last completion; it is not extrapolated forever.
- Three refusal controls: insufficient renewal-rate slack, insufficient
  resource/progress slack, and a divergent waiting-time moment.

For the `ell=2`, `a=8`, 48-slot cases:

| Deficit | Optimized integer buffer, slots | Exact-model worst finite probability, decimal display | Conditional all-time bound, decimal display |
| ---: | ---: | ---: | ---: |
| 2 | 0 | 0.1291361325 | 1 |
| 4 | 8 | 0.0095420143 | 0.6397443431 |
| 8 | 24 | 0.00003140825 | 0.1217024202 |
| 12 | 40 | 0.00000004290189 | 0.0246178863 |

JSON retains rational numerators and denominators. The finite enumeration checks
the declared model, not every physical strategy. The analytic proof, rather
than a finite time horizon, justifies the conditional all-time formula.
The three dead-period rows use different pace parameters and discard different
rate slack; their conservative bounds must not be used to rank native latency.

Run from the repository root with a fresh output path:

```bash
bash scripts/project-preflight.sh
python3 -B formal/pon-nakamoto-v1/pacer_resource_bridge_v1.py --output /tmp/pacer-resource-new.json
```

## 6. References and remaining acceptance

The derivations above are provided in full. The general nonnegative
supermartingale crossing method is standard; see S. R. Howard, A. Ramdas,
J. McAuliffe and J. Sekhon, *Time-uniform Chernoff bounds via nonnegative
supermartingales*, Probability Surveys 17 (2020),
<https://doi.org/10.1214/18-PS321>. The paper supplies concentration methods,
not the actual PoN resource or network premises.

This component advances an explicit mathematical composition dependency.
It does not close native common prefix, early-window disagreement, chain
quality, all-legal quantum/classical resource bounds, independent-domain data
availability or production acceptance. Those original obligations remain in
their current namespaces and retain their original refusal behavior.
