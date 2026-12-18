# Retaining the initial zero-progress interval in the resource bound

## Scope and dependency

This note sharpens the conditional composition in
[Pacer/resource bridge v1](PACER_RESOURCE_BRIDGE_V1.md), without changing its
native premises, original probability law, source mapping, error budgets or
qualification status. Its starting point is the paid-progress lower envelope
proved there. It does not introduce a new consensus protocol or a measured
resource model.

All constants below are fixed or measurable at the original stopping cut
`tau`. The same causal cuts, actual residual potential `V_tau`, and full
execution are used throughout. Time `t` is elapsed since `tau`, and
`P_later=Pr(later mapped native failure | F_tau)` is a conditional
probability. If the start-measurable parameters are random, an unconditional
bound takes the expectation of the displayed conditional bound or a valid
deterministic upper envelope. Write

\[
a=\theta g\nu,\qquad c=b+1/\nu,\qquad
J_g(t)\ge g\nu(t-c)_+,
\]

on the bridge's good progress event. Here `b>=0`, `nu>0`, `g>0`, `theta>0`,
and that event's complement has conditional probability at most
`exp(-eta b)`. In particular, the initial interval has nonnegative progress;
it does not contribute a negative amount of honest work.

## 1. Exact envelope maximum

Assume the same priced new-resource upper envelope
`Q(t)<=beta+rho t`, with `beta,rho>=0` and `rho<=a`. For every causal cut,

\[
Q(t)-\theta J_g(t)
\le \beta+\rho t-a(t-c)_+
\le \beta+\rho c. \tag{1}
\]

**Proof.** On `0<=t<=c`, the expression after `beta` is `rho t`, whose
maximum is `rho c`. On `t>=c`, it is `(rho-a)t+ac`, which is nonincreasing
because `rho<=a` and equals `rho c` at `c`. Both pieces agree at the
boundary. The conclusion includes `rho=0`, `rho=a`, and same-timestamp
causal cuts, because the progress envelope already holds at every such cut.
The supremum over all real `t>=0` is exactly `rho c`; the actual event cuts
need not attain it. QED.

When `rho>a`, this deterministic envelope grows without bound at late times.
This identifies a failed sufficient premise of this method; it is not an
implementation-level insecurity claim.

More generally, a justified nonnegative resource envelope `Q(t)<=q(t)` can
be inserted through the scalar quantity

\[
U(b)=\sup_{t\ge0}\{q(t)-a(t-b-1/\nu)_+\}. \tag{2}
\]

Only a finite, `tau`-measurable upper bound on this supremum is useful. The
envelope must bound the same total priced resource process, including its
shared-resource constraints; one may not grant each component an independent
copy of a shared hardware budget.

## 2. Sharper conditional composition

Retain the bridge's nonnegative supermartingale
`M(t)>=exp(theta A(t)-Q(t))`, with `M(tau)<=V_tau`, and its mapping from a
later native failure to `A(t)-J_g(t)>=d`, with `d>0`. At any mapped crossing,
(1) gives

\[
M(t)\ge \exp\{\theta d-\beta-\rho(b+1/\nu)\}.
\]

The nonnegative supermartingale crossing inequality under the **original
law**, followed by the same union of exceptional events, therefore yields

\[
P_{\rm later}\le
\min\left\{1,\epsilon_{\rm op}+\epsilon_{\rm env}
+e^{-\eta b}
+V_\tau e^{-\theta d+\beta+\rho(b+1/\nu)}\right\}. \tag{3}
\]

No conditioning on a future good event and no independence between progress
and resources are used. The proof consists of a pathwise implication on good
events and an unconditional crossing bound, exactly as in the original
bridge. The general envelope (2) replaces the exponent's `beta+rho c` by
`U(b)` when its premise is available.

For a fixed buffer the resource term in (3), divided by the former term, is

\[
\exp\{-(a-\rho)(b+1/\nu)\}\le1. \tag{4}
\]

Thus the refinement is strict when `rho<a` and all other factors are finite
and positive. Equality holds at the rate boundary `rho=a`. Neither result
establishes the missing native values of these quantities.

## 3. Buffer optimization and a required-deficit formula

For `rho>0`, put

\[
C_\rho=V_\tau e^{-\theta d+\beta+\rho/\nu}.
\]

Assume `0<V_tau<infinity`. The two buffer-dependent terms in (3) are the
strictly convex function `f(b)=exp(-eta b)+C_rho exp(rho b)`. Its unique
constrained minimum on `b>=0` occurs at

\[
b_* = \max\left\{0,
\frac{\log(\eta/(\rho C_\rho))}{\eta+\rho}\right\}. \tag{5}
\]

If `C_rho<eta/rho`, substitution gives

\[
f(b_*)=\frac{\eta+\rho}{\rho}
\left(\frac{\rho C_\rho}{\eta}\right)^{\eta/(\eta+\rho)}. \tag{6}
\]

For `C_rho>=eta/rho`, the minimizer is zero, `f(0)=1+C_rho`, and the clipped
probability bound is one. The transition includes equality. These statements
follow from `f'(b)=-eta exp(-eta b)+rho C_rho exp(rho b)` and `f''(b)>0`.

For a desired residual budget `0<delta<1` after paying the operational and
environment budgets, a sufficient deficit is

\[
d\ge\frac{1}{\theta}\left[
\log V_\tau+\beta+\frac{\rho}{\nu}
-\log\frac{\eta}{\rho}
-\frac{\eta+\rho}{\eta}
 \log\frac{\delta\rho}{\eta+\rho}\right]. \tag{7}
\]

This follows by solving (6) for `C_rho`. Because `delta rho/(eta+rho)<1`,
(7) also implies the interior-optimizer condition. The deficit still means
the original native mapping's
`K_b-B0-BH-w_max-max(s_H,s_V)`, or a justified lower bound. It is not a
successor count, an unpriced amount of useful training, or a free choice of
residual state. The buffer and deficit parameters must be selected before
observing the future, or covered by a separate simultaneous error budget.

For `rho=0`, a stronger direct argument avoids a limiting buffer: `Q<=beta`
and `J_g>=0` imply that a mapped crossing has `A>=d`. The resource crossing
bound is simply `min(1,V_tau exp(-theta d+beta))`, plus any native/resource
envelope exception budgets. No waiting-time premise is needed for this
resource-only implication. This special case does not justify assigning a
real computing system zero new-resource rate.

## 4. Exact finite-model comparison

The companion `pacer_resource_envelope_refinement_v1.py` uses the original
bridge experiment's declared Bernoulli conditional marginals and causal
credit-before-pacer ordering. It introduces no native mining or network code.
For its `z=9/8`, `y=2`, waiting-period parameter `a_s=ell+6`, and
`gamma=17/16`, a buffer `B=a_s b` gives the exact rational bound

\[
\min\{1,\ z^{-a_s b}+y^{-d}\gamma^{a_s(b+1)}\}. \tag{8}
\]

The original premise `gamma^(a_s)<=y` ensures (8) is no larger than the
previous bound at the same buffer. The reference searches every nonnegative
integer `b` until the increasing resource term first reaches one; every
later buffer has clipped bound one and cannot improve the result. It then
compares this optimized infinite-horizon formula with the original exact
finite-horizon maximization over adaptive joint couplings. Finite agreement
is a mathematical cross-check; the displayed proof supplies the all-time
result.

The script also evaluates (5)–(7) at high decimal precision for the **same
hypothetical parameters** as the first bridge. Its output explicitly records
that these are not measured physical rates, a calibrated quantum-work model,
native common-prefix acceptance, or production activation. The new formula
cannot turn the currently unknown source-to-model premises into known ones.

Run with a fresh output path after the project preflight:

```bash
python3 -B formal/pon-nakamoto-v1/pacer_resource_envelope_refinement_v1.py --output /tmp/pacer-envelope-new.json
```

The original bridge, its 82 original mathematical controls, native source
contracts, and all outstanding security obligations retain their identity.
