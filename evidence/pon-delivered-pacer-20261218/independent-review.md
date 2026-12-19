# Independent review of the clipped-progress refinement

The two candidate source identities are pinned in
`envelope-independent-review-result.json`; neither was modified. The independent
checker imports neither mathematical implementation.

**Result:** no error found in the piecewise maximum, original-law composition,
constrained optimizer, deficit inversion, or zero-rate argument, conditional on
the original bridge premises. The native joint-security blocker remains open.

For `c=b+1/nu`, the two affine pieces have slopes `rho` and `rho-a` and agree
at `rho*c`. Thus their maximum is exactly `rho*c` for `0<=rho<=a`, including
both rate boundaries and the initial zero-progress window. On the operational
and progress events, a mapped crossing implies the original-law event
`sup M >= exp(theta*d-beta-rho*c)`. Conditional Ville at the original cut,
then an event union bound, proves the result. Independence and conditioning
on future successful delivery are unnecessary; retaining `V_tau` is necessary.

Independently substitute `x=exp(-eta*b)`. Minimizing
`x+C*x^(-rho/eta)` over `0<x<=1` gives
`x=min(1,(rho*C/eta)^(eta/(eta+rho)))`. This recovers the stated buffer,
including equality at `C=eta/rho`. Uniqueness applies to the raw convex sum;
clipping the probability at one can leave multiple minimizing buffers.

A separate budget-allocation derivation verifies the inversion: feasibility
at target `delta` requires `C<=(delta-x)*x^(rho/eta)`. This expression is
maximized at `x=delta*rho/(eta+rho)`, with the other tail allocated
`delta*eta/(eta+rho)`. Substituting its value into
`log C=log V_tau-theta*d+beta+rho/nu` gives the displayed required deficit.
The assumptions `d>0`, `0<delta<1`, and the original native meaning of `d`
remain in force. At `rho=0`, `J_g>=0` alone gives `A>=d`, so the resource-only
bound requires no waiting-time premise.

**Clarification recommended:** explicitly define
`P_later=Pr(later mapped failure | F_tau)` and repeat that `t` is elapsed
time since `tau`. Parameters measurable at `tau` can make the right-hand side
random. An unconditional statement must take expectation of that conditional
bound, not insert mean parameters into its exponential.

Executed independently: 21 exact rational discrete optimizations using a
first-difference sign change and a separate wide enumerator; 60 optimizer
boundary cases; 3,564 independent budget allocations at 90-digit precision;
and four positive-rate limits approaching the direct zero-rate deficit.
The first review checker used an exact sign test on a rounded zero derivative
at equality and failed by one Decimal ulp. Its source is retained as
`envelope-independent-review-v1-boundary-rounding.py`. The final checker uses
the exact known branch and an explicit 1e-75 numerical tolerance. This is
not an outward-rounded physical acceptance certificate or a candidate-proof
repair. The final checker exits zero and preserves both candidate hashes.

## Additional delivered-progress lemma review

The proposed replacement of the unresolved-pacer `w_max` debit by
`J_del(c)=sum_{T_j+Delta<t_c}[w_j-s_H]_+` is valid at or before the first
crossing. Every included pacer has actually crossed its complete-delivery
deadline. Induction over this delivered prefix, charging `s_H` on every
extension and retaining the previous physical baseline when that increment
is nonpositive, gives `P_b(c)>=S(C0)+J_del(c)` without a global weight cap.

Keep the global greedy ready-pacer sequence under the original law, then
use the deterministic frontier argument only through the first crossing.
A stopped sequence must not be given the global waiting-time law after it
stops. Strict physical inequality is conservative and correct at `Delta=0`:
same-timestamp completions and deliveries remain excluded until a later
physical time. It should not silently become a non-strict inequality.

For the shifted progress bound, directly let
`n=#{j:T_j<t-Delta}`. The next completion satisfies
`T_(n+1)>=t-Delta`. On the original uniform good event it also satisfies
`T_(n+1)<(n+1)/nu+b`, proving
`J_del>=g*max(0,nu*(t-Delta-b)-1)`. This avoids assuming an extra left-limit
cut is in the probability index. For `t<=Delta`, the clipped bound is zero.
The envelope maximum becomes `beta+rho*(b+Delta+1/nu)`.

Complete usable delivery, continued retention, final-parent binding timing,
paid selection deficits, whole initial-window honest competing work,
all-cut first-crossing coverage, and separate pre-anchor observations are
still required. This improves the conditional mathematical mapping; it does
not establish those conditions in the implementation.
