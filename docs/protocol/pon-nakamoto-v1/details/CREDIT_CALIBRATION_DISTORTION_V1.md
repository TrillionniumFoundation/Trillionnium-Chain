# Scalar credit: exact calibration and minimax distortion

Status: **conditional algebra for stipulated cost functions; native consensus
qualification remains HOLD_NO_GO**.

This note quantifies a scoring limitation. It is not a physical cost certificate
for W1, a protocol recommendation, or a common-prefix, growth or quality proof.

## 1. Cost model and definition

Fix a nonempty difficulty set containing its distinct positive minimum and
maximum, `d0 < d1`, and put `R = d1/d0`. The set may be discrete. Stipulate the
ideal classical and constant-success quantum cost surrogates

\[
 C_C(D)=c_C D,\qquad C_Q(D)=c_Q\sqrt D,
 \qquad c_C,c_Q>0.
\]

The constants are fixed across difficulties. They may encode different costs
per query or fixed success-probability conventions. These assumptions do not
make the functions exact descriptions of physical hardware. A change in oracle
implementation, preprocessing, setup, restart behavior, success probability,
proof construction or transport can invalidate this cost model.

For any positive scalar score `s`, define calibration distortion by the ratio
between its largest and smallest score per unit cost:

\[
 \kappa_X(s)=
 \frac{\sup_D s(D)/C_X(D)}{\inf_D s(D)/C_X(D)},
 \qquad X\in\{C,Q\}.
\]

If the score-per-cost ratio is unbounded above or has infimum zero, its
distortion is infinity. Otherwise the distortion is at least one. Positive
constant rescaling of either cost function or of the score does not change
distortion. Exact calibration means distortion one. Scores here are arbitrary
positive real functions of difficulty alone, without integer or protocol
constraints.

## 2. Exact minimax value

**Proposition.** Every positive scalar score satisfies

\[
 \max\{\kappa_C(s),\kappa_Q(s)\}\ge R^{1/4}.
\]

The mathematical witness `s(D)=D^(3/4)`, up to a positive constant, attains
equality. Consequently

\[
 \inf_{s>0}\max\{\kappa_C(s),\kappa_Q(s)\}=R^{1/4}.
\]

This witness is not a proposal to replace native credit.

**Proof.** Set `a=s(d1)/s(d0)`. The endpoint ratios of classical and quantum
score per cost are respectively `a/R` and `a/sqrt(R)`. Their logarithms differ
by `(log R)/2`. At least one logarithm therefore has absolute value at least
`(log R)/4`. For any positive function, its supremum-to-infimum ratio is at
least an endpoint ratio and its reciprocal. Thus at least one distortion is
at least `R^(1/4)`.

For the witness, classical score per cost is proportional to `D^(-1/4)` and
quantum score per cost to `D^(1/4)`. Both distortions equal `R^(1/4)`. This
proves the optimum. No differentiability or power-law assumption is made about
the competing score. The proof works on any difficulty set retaining the two
endpoints. QED.

Exact simultaneous proportionality to `D` and `sqrt(D)` is therefore impossible
on any such set with `R>1`. The statement concerns these two specified cost
functions, not every possible hybrid consensus architecture.

## 3. Exact geometric control

Take `D_j=16^j` for `j=0,...,m`, with integer `m>=1`. Then `R=16^m` and the
witness scores are the integers `s_j=8^j`. After removing fixed positive cost
constants, the classical and quantum score-per-cost ratios are `2^(-j)` and
`2^j`. Both distortions equal `2^m=R^(1/4)`.

Linear credit instead has quantum distortion `4^m`; square-root credit has
classical distortion `4^m`. These are exact arithmetic controls of stipulated
cost functions, not mining experiments. Increasing the ideal difficulty ratio
from `R` to `K R`, for `K>=1`, increases the optimal distortion by `K^(1/4)`.

## 4. General positive costs and varying coefficients

For any two specified positive cost functions `C_1,C_2` on the same set, suppose
their ratio has finite positive infimum and finite supremum. Put

\[
 K=\frac{\sup_D C_1(D)/C_2(D)}{\inf_D C_1(D)/C_2(D)}.
\]

Then the exact optimum over positive real scores is

\[
 \inf_{s>0}\max\{\kappa_1(s),\kappa_2(s)\}=\sqrt K.
\]

To see the lower bound, let `osc(g)=sup(g)-inf(g)`. The identity

\[
 \log(C_1/C_2)=\log(s/C_2)-\log(s/C_1)
\]

and subadditivity of oscillation give

\[
 \log K\le \log\kappa_1(s)+\log\kappa_2(s).
\]

At least one distortion is at least `sqrt(K)`. The witness
`s=sqrt(C_1 C_2)` attains this value: its two score-per-cost functions are
reciprocals, each with distortion `sqrt(K)`. Supremum or infimum attainment is
not required. This identity does not identify the actual W1 cost functions.

Suppose more specifically that

\[
 C_C(D)=a_C(D)D,\qquad C_Q(D)=a_Q(D)\sqrt D,
\]

where the positive coefficient functions have known finite variation factors

\[
 V_C=\frac{\sup a_C}{\inf a_C},\qquad
 V_Q=\frac{\sup a_Q}{\inf a_Q}.
\]

Endpoint comparison gives

\[
 \frac{C_C(d_1)/C_Q(d_1)}{C_C(d_0)/C_Q(d_0)}
 \ge \frac{\sqrt R}{V_C V_Q}.
\]

Applying the general result, and the universal lower bound of one on
distortion, yields

\[
 \max\{\kappa_C(s),\kappa_Q(s)\}\ge
 \max\{1,R^{1/4}/\sqrt{V_C V_Q}\}.
\]

Without coefficient-variation bounds, the ideal `R^(1/4)` result does not
establish a physical calibration bound. Additive setup, proof or communication
costs must be included in the specified cost functions rather than absorbed
without justification into difficulty-independent constants.

## 5. Inclusive target and native integer credit

Under the additional uniform-256-bit-ticket premise, inclusive target `T` has
success probability `p(T)=(T+1)/2^256`. Its ideal mean-query difficulty is

\[
 D(T)=\frac{2^{256}}{T+1}.
\]

The native contribution is `W(T)=floor(D(T))`, subject to separate nonzero-target
and target-limit rules. `D` in the proposition is the ideal real quantity, not
native integer `W`. On a permitted target set, `R` must be computed from exact
`D(T)` endpoints. Replacing `D` by `W` may merge different difficulties,
especially near the easiest targets.

Integer-root scores introduce additional rounding and ties and do not inherit
the witness's exact equality without a separate argument. The geometric control
in section 3 illustrates ideal cost functions; it does not assert that every
listed difficulty has an allowed native target or a reachable native history.
Any proposed target encoding and transition schedule require their own checks.

Uniform-ticket premises, legality of parent-dependent target histories, and a
reduction from every complete legal W1 strategy to the ideal search model remain
unproved obligations here. Neither this calibration result nor an expected-cost
ratio gives a common-prefix, chain-growth, chain-quality or settlement-failure
bound. It supplies no security probability for six confirmations.


### 5.1 Exact credit loss on the installed arithmetic domain

The following result closes an integer-rounding and conditional-moment
subproblem. It does not close a W1 cost lower bound. The reviewed files at
Chain commit 017149cc83a910426d39eda5f1e63e515c7e8e2f are:

- [native required work](../../../../trillionnium/crates/trnm-pon-node/src/consensus.rs),
  required_work: reject zero target and divide 2^256 by T+1 using checked
  512-bit work arithmetic;
- [development profile](../../../../config/pon/devnet-v1.json): initial target
  and pow_limit are 2^255-1, depth and work multiplier are both six,
  and production activation is false;
- [independent native-domain reference](../../../../formal/pon-nakamoto-v1/native_consensus_reference_v1.py),
  work: the same inclusive quotient on the nonzero u256 function domain.

The function domain and installed profile domain differ. In particular, the
arithmetic work function can evaluate larger nonzero u256 targets; that does
not make them admissible under this development profile. No assertion that
every arithmetic target is reachable by legal native retarget history is made.

Put Q=2^256, a=T+1, and w=floor(Q/a). **Stipulate** that a counted attempt has
a fresh conditionally uniform ticket, that its target is fixed before that
ticket, and that every attempt is counted, including failures. Then
B=1[ticket<=T] has probability p=a/Q, and its nominal credited output is X=wB.
Euclidean division gives the exact identities

\[
 \mu(T)=\mathbb E[X]=\frac{a\lfloor Q/a\rfloor}{Q}
       =1-\frac{Q\bmod a}{Q},\qquad
 \operatorname{Var}(X)=p(1-p)w^2.                              \tag{5.1}
\]

Hence 1-p < mu <= 1. The mean need not be one. Replacing the integer credit
by real 1/p would change the mathematical object under study.

**Proposition (installed half-limit domain).** Over every integer
1<=T<=Q/2-1,

\[
 \mu_* \le \mu(T)\le1,\qquad
 \mu_*=\frac{2(\lfloor Q/3\rfloor+1)}{Q}
       =\frac23+\frac{4}{3Q}.                               \tag{5.2}
\]

Both extrema are attained on the arithmetic domain. Equation (5.2) remains a
bound on any subset of reachable targets, but attainment on such a subset is
not established.

**Proof.** Here w>=2. If w=2, its least possible integer denominator is
a=floor(Q/3)+1; 2a/Q is increasing in a, giving the displayed minimum in that
interval. If w>=3, then a>Q/(w+1), so wa/Q>w/(w+1)>=3/4. The w=2 minimum
is below 3/4 for this Q. Since 2^256 mod 3=1, its exact value is
2/3+4/(3Q). The upper bound follows from the division remainder and is attained
at a=Q/2. QED.

The same expression 2(floor(Q/3)+1)/Q holds for the power-of-two finite
controls Q>=16. At Q=16 it equals 3/4, while every w>=3 case is strictly
larger. For powers of two Q>=32, its bound 2/3+2/Q<3/4 completes the same
argument. The special remainder simplification in (5.2) is for the native even
exponent 256, not every toy bit width.

If complete classical attempt cost were a common positive constant c,
mean nominal credit per cost would be mu(T)/c; rounding alone would give an
arithmetic-domain ratio 1/mu_*<3/2. This conditional statement is neither an
estimate of actual W1 costs nor a description of quantum strategies. It is
not a proposal to modify integer credit, target rules or historical chainwork.

### 5.2 Predictable targets and bounded stopping

Let F_i contain the completed classical history after attempt i. Before
attempt i, select T_i using F_(i-1), and require

\[
 \Pr(B_i=1\mid F_{i-1})=p_i=(T_i+1)/Q.                       \tag{5.3}
\]

Thus successful indicators need not be identically distributed or
unconditionally independent. The conditional fresh-ticket premise itself is
a substantive assumption; it is not authenticated by a stored hash, source
pin, ordinary signature or finite mathematical test.

Write w_i=floor(1/p_i), X_i=w_i B_i, S_n=sum_(i<=n) X_i, and
A_n=sum_(i<=n) mu(T_i). Then S_n-A_n is an integrable martingale at every
finite deterministic horizon: each conditional increment has mean zero. Its
predictable conditional variance sum is sum p_i(1-p_i)w_i^2.
A mean bound is not a tail bound.

For any bounded stopping time N, with the decision to start each attempt
made before its outcome,

\[
 \mathbb E[S_N]=\mathbb E[A_N],\qquad
 \mu_*\mathbb E[N]\le\mathbb E[S_N]\le\mathbb E[N].             \tag{5.4}
\]

To prove the stopped identity, expand through a deterministic bound on N.
The event N>=i is in F_(i-1), so conditioning annihilates each stopped
centered increment. There is no appeal to an unjustified unbounded stopping
rule.

If a separately justified common resource account pays at least c_min>0 for
**every** counted attempt and its actual total is at most R pathwise, then
N<=floor(R/c_min) and

\[
 \mathbb E[S_N]\le\lfloor R/c_{\min}\rfloor.                   \tag{5.5}
\]

This is an implication, not a new proof of c_min. Preparation, failed,
cancelled, unpublished or reused work cannot be silently removed from that
account. A cooperative timeout or sampled CPU allowance does not by itself
establish the pathwise resource premise. No physical-time growth follows
without qualified participation, scheduling, verification and delivery.

S is nominal fresh-ticket production, counted once per attempt. Actual eligible
or active-chain credit may be smaller because other checks, delivery,
competition or retention fail. The upper expectation can dominate a justified
smaller process; the lower expectation in (5.4) does not transfer automatically
to that process or to honest business service.

### 5.3 Exact conditional moments and an anytime mathematical bound

For a positive rational z fixed before observing outcomes, put

\[
 m_i(z)=1-p_i+p_i z^{w_i},\quad
 G_n(z)=\prod_{i=1}^n m_i(z),\quad
 Z_n(z)=z^{S_n}/G_n(z).                                      \tag{5.6}
\]

Under (5.3), Z_0=1 and Z_n is a nonnegative unit-mean martingale:
the denominator's next factor is known before the outcome, and
E[z^(X_i)|F_(i-1)]=m_i(z). For any fixed 0<alpha<1,

\[
 \Pr\{\exists n:Z_n(z)\ge1/\alpha\}\le\alpha.                  \tag{5.7}
\]

For a finite horizon, stop at the first crossing or at that horizon. The
stopped expectation remains one, and each crossing contributes at least
1/alpha; hence the bound. Increasing horizons and monotonicity give (5.7).
This avoids assuming that multiplying unconditional average moments is valid.

For z>1, (5.7) is an upper boundary on nominal production relative to its
predictable exponential normalizer G_n; for 0<z<1, it gives the corresponding lower direction.
It is not a constant-gap bound without a separately justified bound on G_n.
For rational alpha, an exact rational crossing test needs no logarithms or
floating-point rounding; the mathematical inequality also holds for real alpha.
This mathematical alpha is **not** a native six-confirmation risk.

A predeclared finite mixture sum_j pi_j Z_n(z_j) with nonnegative weights
summing to one preserves the martingale and (5.7). Choosing the most favorable
z after reading the path does not preserve that conclusion. The finite
controls explicitly distinguish a fixed mixture from a post-hoc maximum.

This supplies an elementary exact moment for a specified classical
fresh-ticket component. It does not supply the
[joint production-tail contract](JOINT_PRODUCTION_TAIL_V1.md)'s actual
Y=A+E or qualified pacer J: entry/carryover debt, retained quantum state,
lawful action coverage, initial potential, service and native fork mapping
remain separate requirements.

### 5.4 Bounded arithmetic implementation and verification scope

The [finite evaluator](../../../../formal/pon-nakamoto-v1/native_target_credit_moments_v1.py)
uses exact fractions for (5.1), (5.2) and (5.6), and checks three fixed source
digests before reporting the installed parameter facts. Its source observation
is limited to those files, not a build closure, actual executable, operator
authentication or atomic snapshot against a privileged writer. It reports
CONDITIONAL_MATHEMATICS_ONLY and HOLD_NO_GO, with all native-cost, runtime,
quantum, model-benefit and production qualifications false.

Very hard native targets have enormous exponents w; the evaluator refuses
to materialize a rational moment above its fixed result-size budget. It does
not approximate that value, silently reduce difficulty or change native rules.
The symbolic theorem is separate from the finite evaluator's resource bounds.

The [independent controls](../../../../formal/pon-nakamoto-v1/test_native_target_credit_moments_v1.py)
have the following predeclared scope:

- all 4,079 targets for half-limit toy widths 4 through 12, explicitly counting
  11,176,592 tickets and independently counting quotient groups;
- native 256-bit boundary/divisor controls compared with the existing
  independent native-domain arithmetic reference;
- exact literal-population variance and moment controls for widths 4–7;
- complete eight-step binary trees for one predeclared history-dependent
  controller, stopped resource accounting, both moment directions and fixed
  mixture versus retrospective-maximum semantics;
- source pins, profile versus function-domain separation, finite arithmetic
  limits and retained false qualification flags.

These are normal arithmetic controls. They produce no blocks, execute no W1
proof search, generate no network traffic, and establish no native vulnerability.
Toy targets and the controller are not asserted to be reachable native DAA
histories. Exhaustive finite checks support the implementation; the general
propositions rest on the proofs above and their stated premises.

Run the exact component controls from the repository root:

    python3 formal/pon-nakamoto-v1/test_native_target_credit_moments_v1.py
    python3 formal/pon-nakamoto-v1/native_target_credit_moments_v1.py

Both are separate from project preflight, whole-workspace native validation
and existing qualification gates. Publication records the three reviewed
documentation identities for this document, the formal README and the sole
development plan in the PQ corpus. The accompanying
[authority-register correction](../../../security/PQ_AUTHORITY_EFFECT_REGISTER_V1.md#current-ingress-source-correspondence-2026-12-14)
refreshes a separate 44-path source map and its fixed lock; it grants no runtime
or PQ qualification. Required source rosters, historical provenance and all
false qualification flags remain unchanged. No native source bytes are changed.
The credit component's three runtime/reference input pins, unknown parameters,
work targets, confirmation threshold, signed domains, stored schemas, old
failures and production flags remain unchanged.


## 6. Primary-source boundaries

- [Garay, Kiayias and Leonardos, *The Bitcoin Backbone Protocol with Chains
  of Variable Difficulty*, ePrint 2016/1048](https://eprint.iacr.org/2016/1048).
  The classical variable-difficulty analysis uses an explicit synchronous query
  model and constraints on changing participation. A population-share statement
  alone cannot replace these conditions.
- [Cojocaru, Garay, Kiayias, Song and Wallden, *Quantum Multi-Solution Bernoulli
  Search with Applications to Bitcoin's Post-Quantum Security*, Quantum 7,
  944 (2023)](https://quantum-journal.org/papers/q-2023-03-09-944/).
  The analyzed backbone has fixed target probability and classical honest
  parties. Its quantum query bound is not a physical W1 cost certificate.
- [Bailey and Sattath, *51% Attack via Difficulty Increase with a Small Quantum
  Miner*, arXiv:2403.08023v2](https://arxiv.org/html/2403.08023v2).
  The simplified search model motivates comparing cumulative credit against
  ideal Grover scaling; it does not establish this candidate's physical costs.
  The minimax proposition above is a separate elementary derivation, not a
  theorem attributed to that paper.
- [Garay, Kiayias and Shen, *Fast Difficulty Adjustment in Proof-of-Work
  Consensus*, ePrint 2026/1116](https://eprint.iacr.org/2026/1116).
  This is a parallel-chain and approximate-agreement construction. Its advertised
  adjustment speed does not qualify the candidate's existing retarget or mixed
  classical/quantum security. No unverified theorem constant is imported here.

The [joint production-tail note](JOINT_PRODUCTION_TAIL_V1.md) addresses a
different, conditional probabilistic interface. Neither note changes the
[joint qualification register](JOINT_CONSENSUS_QUALIFICATION_V1.md).
