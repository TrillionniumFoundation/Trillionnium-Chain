# Delivered paid pacers without a global maximum block weight

## Result and retained premises

This is an alternative conditional reduction to
[Native execution, Section 4](NATIVE_EXECUTION_CERTIFICATE_V1.md). It counts
only pacers whose complete delivery deadline has strictly passed. The resulting
native deficit does not subtract a global `w_max`; complete-delivery latency
instead appears explicitly in the progress envelope. The first-crossing,
inventory, parent-selection, validity, retention, clocks and original-law
resource obligations remain necessary.

Retain that section's contracts 1–4, its locally finite ordered causal cuts,
and the same complete-delivery and final-parent-production bounds
`Delta=Delta_pub>=0` and `Gamma>=0`. Put `L=Delta+Gamma`. The common analysis
set must include the original confirming node, all relevant honest miners and
all observation nodes under comparison. Every candidate used as a retained
baseline must remain fully usable, with all original dependencies and owners.
A cached score does not satisfy this premise.

The anchor is `C0`, the target block is `b`, the start cut is `tau`, and the
anchor is completely delivered by the end-of-timestamp cut at `tau+Delta`.
All physical times below are relative to `tau`. The initial honest off-branch
window still ends at `L`. Honest pacers are selected greedily strictly after
that window, with strict physical spacing greater than `L`. Write their
completion times as `T_j` and paid increments as `g_j=[w_j-s_H]_+`. Finite
weights may vary without a common upper bound. Define `ell=max(s_H,s_V)`.
As in the original ledger, `p=parent(b)` and the fixed anchor margin is
`K_b=S(C0)-S(p)`; `B0` is the all-branch initial ready inventory above that
same score reference, not a newly chosen fork-dependent inventory.
The greedy ready-pacer sequence is defined on the whole original execution,
including after a possible first crossing. Its original-law waiting-time
premise is not asserted for a process stopped at that crossing. The retained
frontier comparison below uses only its prefix up to the first crossing.

## 1. A deterministic delivered-progress reduction

At a causal cut `c` with elapsed physical time `t`, define

\[
J_{\rm del}(c)=\sum_{j:\ T_j+\Delta<t}g_j. \tag{1}
\]

The strict inequality intentionally excludes a pacer at its delivery-deadline
timestamp, even if that particular cut is already after delivery. It supplies
one conservative process valid at every causal cut, including cuts before
some same-timestamp delivery subevents. The selected terms form a prefix.

Let `rho_*` be the original first cut, starting at the full anchor-delivery
deadline, where a ready `b`-free chain has score at least the common available
`b` frontier minus `ell`. A later qualified `b`-free observation entails such
a crossing. Under the retained contracts,

\[
A(\rho_*)-J_{\rm del}(\rho_*)
\ge K_b-B_0-H_{\rm init}-\ell. \tag{2}
\]

**Proof.** Before the crossing, an honest final parent binding cannot choose a
`b`-free parent at or after full anchor delivery: the paid parent-selection
lag would itself imply an earlier crossing. Thus every new honest `b`-free
completion by the crossing belongs to the original initial window, and its
total weight is at most `H_init`. This is the original first-crossing
argument; it does not assume common prefix in advance.

Every pacer counted in (1) completed strictly before the crossing. Its final
binding is strictly after the anchor deadline. Each later pacer's binding is
strictly after the previous pacer's complete-delivery deadline, since
`T_j-Gamma>T_(j-1)+Delta`. Consequently all counted pacers contain `b`.
Let `B_j` be the maximum score of the anchor and the first `j` such pacers.
At the next binding the retained best baseline is available, so the new
pacer has score at least `B_(j-1)-s_H+w_j`. Retaining the previous baseline
therefore gives

\[
B_j\ge B_{j-1}+[w_j-s_H]_+,
\qquad B_j\ge S(C0)+\sum_{i\le j}g_i. \tag{3}
\]

At the crossing every term counted in (1) has already passed its complete
delivery deadline. Retention makes its best prefix baseline available at
every analysis node. The common frontier is therefore at least
`S(C0)+J_del(rho_*)`, with no subtraction for an unresolved pacer.
The ready `b`-free witness has score at least that frontier minus `ell`.
Its score is at most `S(p)+B0+A+H_init`, by the original all-branch ledger.
Subtract the same fixed reference score `S(p)` and rearrange to obtain (2).
When the crossing is in the initial window, the pacer sum is zero and the
argument reduces to the retained anchor frontier. QED.

The proof needs no common upper bound on `w_j`. It still prices `s_H` at
every pacer and does not turn a weight at or below `s_H` into progress.
For observations before complete anchor delivery, the original separate
early-window condition remains; (2) does not cover that interval.

## 2. Original-law delayed renewal progress

Use the conditional waiting-time moment and renewal feasibility from
[Pacer/resource bridge v1](PACER_RESOURCE_BRIDGE_V1.md). Thus
`T_j=sum_(i<=j)(L+E_i)`, `E_i>0`, and for the chosen `eta,nu>0`,

\[
\Pr\{\exists j\ge1:T_j-j/\nu\ge b_0\mid\mathcal F_\tau\}
\le e^{-\eta b_0}. \tag{4}
\]

The buffer is `b_0` to distinguish it from target block `b`. Assume a
justified lower bound `g_j>=g>0`. Off the exceptional event in (4),

\[
J_{\rm del}(c)
\ge g\nu\bigl(t-b_0-\Delta-1/\nu\bigr)_+. \tag{5}
\]

**Proof.** For `t<Delta` the right side is zero. Otherwise put `u=t-Delta`
and `n=#{j:T_j<u}`. The next completion has `T_(n+1)>=u`, including equality
at the deliberately excluded deadline. On the good event,
`u<=T_(n+1)<(n+1)/nu+b_0`; hence `n>nu(u-b_0)-1`. Multiply by `g`, use
nonnegativity, and substitute `u`. This covers `Delta=0` and every
same-timestamp cut. No fresh renewal process, independence or residual-state
reset is introduced by shifting observation time. QED.

The waiting-time premise and `nu<lambda/(1+lambda L)` retain their original
meaning. Adding `Delta` to the first progress envelope does not change the
long-run rate condition. Target spacing or a sampled mean is not that premise.

## 3. Resource composition and usable deficit

Let `K_lower<=K_b`, `B0`, `BH` and `ell` be justified start-measurable bounds,
covering the original all-branch ledger and complete initial window, and set

\[
d_{\rm del}=K_{\rm lower}-B_0-B_H-\ell>0. \tag{6}
\]

The fixed `K_b` lower-bounds the larger fork-cut margin `S(C0)-S(a)` for
every common ancestor `a` strictly before `b`. Under the actual
six-successor and six-times-inclusion-work rule, that anchor margin is at
least `7*w(b)`, once its original native identities are established. This is
a lower margin, not a security probability; initial inventory, honest
off-branch work and selection deficits still have to be paid.

Retain the residual-state supermartingale `M>=exp(theta A-Q)`,
`M_tau<=V_tau`, and whole-execution priced envelope `Q(t)<=beta+rho t`, with
`0<=rho<=theta g nu`. The
[clipped-envelope refinement](PACER_RESOURCE_ENVELOPE_REFINEMENT_V1.md)
applied to (5) gives, for the conditional probability
`P_later=Pr(later mapped native failure | F_tau)`,

\[
P_{\rm later}\le\min\left\{1,\epsilon_{\rm op}+\epsilon_{\rm env}
+e^{-\eta b_0}
+V_\tau e^{-\theta d_{\rm del}+\beta+
                   \rho(b_0+\Delta+1/\nu)}\right\}. \tag{7}
\]

Every parameter is fixed or measurable at `tau`. All exceptional-event
budgets cover the same original execution, conditional on the same start.
In particular, `BH` covers the whole future initial window, not just
inventory already visible at `tau`. No future good-event conditioning is used
to establish the supermartingale property. With start-measurable random
parameters, an unconditional result takes the expectation of this conditional
bound or uses a valid deterministic upper envelope.

For `rho>0`, the buffer and required-deficit formulas in the refinement apply
with `C=V_tau exp(-theta d_del+beta+rho(Delta+1/nu))`. The extra delivery cost
is explicitly `rho Delta`. The actual source mapping, positive paid progress,
complete delivery, initial debt, state potential, resource theorem and
physical calibration remain obligations after eliminating a global cap.

If a valid common cap `w_max` is independently available, compare (7) with
the prior clipped bound at the same buffer and anchor/inventory inputs.
When both mapped deficits are positive, the new resource term divided by
the old one is

\[
\exp\{-\theta w_{\max}+\rho\Delta\}. \tag{8}
\]

With `g<=w_max`, `rho<=theta g nu`, `Delta<=L`, and `nu L<1` for `L>0`,
this ratio is below one. For `L=0`, `Delta=0` and the same conclusion follows
from a positive cap. This comparison need not substitute the broad native
numerical maximum `2^255` for a representative physical weight. The new
reduction remains meaningful without a common cap.
If subtracting the old cap makes its deficit nonpositive, that older
interface returns one; the new positive-deficit reduction can still apply.

## 4. Finite mathematical checks and acceptance boundary

The companion `delivered_pacer_bridge_v1.py` checks retained score frontiers,
strict publication-deadline cuts, shifted progress and resource-envelope
maxima with exact integers and rational numbers. Declared score models include
paid-zero increments and large finite weights. These are mathematical values,
not accepted native blocks or generated work proofs. Progress coverage ends at
each supplied finite schedule's last delivery deadline; the analytic argument
supplies the conditional all-time statement.

The original native execution code, fixtures, current qualification record
and refusal behavior remain unchanged. This removes a mathematical need for
a global honest-pacer weight cap within this alternative reduction. It does
not establish native common prefix, quantum work hardness, independent-domain
availability, learning gains or production readiness.
