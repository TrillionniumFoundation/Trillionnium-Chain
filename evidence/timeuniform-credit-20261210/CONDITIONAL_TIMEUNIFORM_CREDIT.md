# Conditional credit bounds that remain valid under adaptive stopping

Status: conditional mathematical derivation; no protocol, activation, proof-use,
production, common-prefix, or quantum qualification is changed.

## 1. Exact scope

The previously recorded fixed-n Freedman corollary controls one predetermined number
of attempts. Reusing a fixed-n error probability after repeatedly inspecting the
same accumulating sequence is not justified by those statements. This note
provides a separate time-uniform result for the **assumed classical conditional
Bernoulli model**, with the assumptions written into the theorem.

Let F_0 subset F_1 subset ... be the full analysis filtration. Each X_i is
F_i-measurable. Before attempt i,
p_i is F_(i-1)-measurable and 0 < p_i <= 1, and

    P(X_i=1 | F_(i-1)) = p_i,       X_i in {0,1},
    W_i = floor(1/p_i),            Y_i = W_i X_i,
    C_n = sum_(i<=n) Y_i.

This is a condition on the distribution given the complete preceding history,
not a marginal-frequency assertion. Different attempts need not be identically
distributed, and p_i may depend on already observed outcomes. The conditional
Bernoulli premise has not been established for every implemented PoN strategy.
One must not additionally condition on the entire future realized target
sequence: with adaptive targets that may reveal future outcome information.

For the fixed half-space target profile, the arithmetic identification is
p_i=(T_i+1)/2^256, W_i=floor(2^256/(T_i+1)). The prior source review
credit_target_source33_root_readback.json binds the actual commit
33e8a7256f54328c8bb764d3fa09f75bf52fa3a9. Its pow-limit, ancestry and helper
limitations remain in force. This note does not reclassify a probability chosen
from observed successes as a predictable probability, and does not establish
that an arbitrary target sequence can arise from the retarget implementation.

## 2. An exact nonnegative martingale

Fix a finite constant z>0, chosen before inspecting the sequence, and define

    A_i(z) = 1 - p_i + p_i z^W_i,
    M_0(z) = 1,
    M_n(z) = product_(i<=n) [ z^Y_i / A_i(z) ].

A_i is positive, finite and predictable. At every step,

    E[z^Y_i / A_i(z) | F_(i-1)]
      = ((1-p_i) + p_i z^W_i) / A_i(z)
      = 1.

Consequently M_n is a nonnegative martingale with E[M_n | F_0]=1 for every
finite n. No common deterministic W_max is needed for this identity: p_i>0
makes each individual W_i finite. This removes a mathematical bounded-range
requirement from this particular construction; it does not make huge exponents
or unknown attempt histories computationally practical.

For any 0<delta<1,

    P(exists n>=0: M_n(z) >= 1/delta | F_0) <= delta.             (1)

For completeness, take tau to be the first threshold crossing. For every finite
m, bounded optional stopping gives E[M_(tau wedge m) | F_0]=1. Nonnegativity
implies P(tau<=m | F_0)/delta <= 1. Let m increase without bound and apply
continuity of probability to the increasing events {tau<=m}. This proves (1).
It does not require, or assert, E[M_tau]=1 at an unbounded stopping time.

This is an application of the classical nonnegative-martingale maximal
inequality, not a new cryptographic or blockchain security theorem.

## 3. Explicit upper and lower credit boundaries

Write K_n(z)=sum_(i<=n) log A_i(z), with natural logarithms. For fixed z>1,
(1) implies

    P(exists n:
        C_n >= [K_n(z) + log(1/delta)] / log z | F_0) <= delta.  (2)

For fixed 0<z<1 the denominator is negative, and the inequality reverses:

    P(exists n:
        C_n <= [K_n(z) + log(1/delta)] / log z | F_0) <= delta.  (3)

The sign reversal is essential. A negative lower boundary at an early n can
be vacuous because C_n>=0; it must not be clipped upward while retaining the
same stated probability. z=1 gives M_n=1 and no informative credit boundary.

A centered form uses mu_i=p_i W_i and, for real lambda,

    Lambda_n(lambda) =
      sum_(i<=n) log[(1-p_i) exp(-lambda mu_i)
                     + p_i exp(lambda (W_i-mu_i))]
      = K_n(exp(lambda)) - lambda sum_(i<=n) mu_i.

For fixed lambda>0, simultaneously over time except on a delta-probability set,

    C_n - sum mu_i
      < [Lambda_n(lambda)+log(1/delta)] / lambda,

and an independently budgeted lower tail is obtained by replacing lambda with
-lambda:

    sum mu_i - C_n
      < [Lambda_n(-lambda)+log(1/delta)] / lambda.

A two-sided claim needs a split of the total error budget or a valid mixture.
It cannot spend the full same delta twice and still call the combined error
delta. The earlier mu_i>2/3 bound only applies under that fixed profile's
separately established target-history conditions.

## 4. Valid choice among boundaries

Choose a finite or countable family z_j>0 and positive weights w_j with
sum_j w_j=1, all fixed in F_0. Nonnegative conditional summation gives

    Mbar_n = sum_j w_j M_n(z_j)

as a mean-one nonnegative martingale, so the threshold 1/delta controls its
ever-crossing probability by delta. For the individual grid boundaries, the
following is also valid:

    P(exists n,j: M_n(z_j) >= 1/(delta w_j) | F_0) <= delta.    (4)

Indeed, any such event forces Mbar_n>=1/delta. Equivalently one can apply
the individual bounds with error allocations delta w_j and a countable union
bound. Therefore choosing the most useful grid boundary after observing data
is allowed **with that allocation**, not with an unpenalized post-hoc choice
of z. Taking the largest of several e-values and using the original unadjusted
threshold is not justified. Zero weights, if present, are ignored.

A separate extension allows z_i>0 to be chosen predictably before attempt i;
the stepwise conditional normalization still gives a martingale. Its log
numerator is sum_i (log z_i)Y_i, so the fixed-z formulas (2) and (3) no longer
describe an unweighted C_n boundary. Predictability does not permit choosing
z_i after seeing X_i.

Repeatedly restarting an analysis or selecting among forks also spends an
error budget. A prespecified family of restarted campaigns with conditional
budgets delta_k and sum_k delta_k<=delta admits a union bound. This observation
does not establish a usable lifetime budget for the implemented network, and
does not justify resetting an exhausted budget for free.

## 5. Exact finite arithmetic control

check_timeuniform_credit_exact.py enumerates all 4,096 paths through a depth-12
binary tree. At each node, the next p is selected using only the current depth,
the number of prior successes, and the preceding bit. It uses the fixed dyadic
set {1/2,1/4,3/8,5/16,7/32}, all represented exactly by fractions. These values
also have an exact 256-bit target-grid representation, which is checked only
as arithmetic, not as retarget reachability.

The four predetermined z values are 3/2, 2, 2/3 and 1/2, with weights 1/4 and
total delta=1/20. The control enumerates actual probability mass under this
specified abstract model; it uses no Monte Carlo sample and no floating-point
tail estimate. It checks the probability mass and martingale means at every
depth, the means stopped at the first component/mixture threshold or the
finite horizon, and the exact finite crossing probabilities.

This finite check helps catch sign, weighting and stopping bookkeeping
mistakes. It is not the proof of the infinite-horizon result, does not execute
a chain or a node, and does not validate cryptographic uniformity, a proof
system, retarget reachability, resource efficiency, or network delivery.

## 6. Remaining obligations

The result requires the correct filtration and an eligible attempt sequence.
A blockchain normally exposes selected successful blocks, while failed
queries, withheld results and private strategies are not all observable.
Substituting that selected success-only history for this attempt-indexed
process changes the model and is not covered.

The new bound supplies no lower bound on physical cost per useful attempt,
no conversion from CPU/GPU/ASIC resource share to a number of fresh queries,
and no measured bound on strategic efficiency Gamma. It does not establish
which generated credits are delivered, accepted, or retained on the eventual
chain. Parent selection, duplicate opportunities, private branches and
reorganizations need their own reduction and accounting.

The classical conditional Bernoulli process is not a quantum-query process.
No QROM reduction, coherent-query accounting, lifetime security parameter,
128-bit claim, end-to-end quality guarantee, or PoN common-prefix theorem
follows from (1)--(4). The joint production obligations remain OPEN.

## Primary mathematical source

Howard, Ramdas, McAuliffe and Sekhon, *Time-uniform Chernoff bounds via
nonnegative supermartingales*, arXiv:1808.03204. Root opened the current primary
PDF on 2026-12-10; its title page identifies v9, 23 November 2026. Lemma 1,
section 2.3 and the bounded-stopping proof in section 6.1 support the maximal
inequality used here. The Bernoulli normalization and credit-specific
assumptions above are derived explicitly in this note.

https://arxiv.org/abs/1808.03204v9
https://arxiv.org/pdf/1808.03204v9

No verbatim prose from the paper is reproduced.
