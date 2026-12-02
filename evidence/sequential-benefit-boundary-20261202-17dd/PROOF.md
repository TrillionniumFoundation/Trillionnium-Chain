# Conditional evidence during continuing candidate search

This derivation continues the existing plan's independent-evaluation and
candidate-search boundary. It changes no Chain runtime, payment policy, signed
domain, evaluator authority or activation. The reference arithmetic is
**DENY_ALL**. Its purpose is to state one sufficient statistical condition for
continuing the research without making a fixed public panel into a reward oracle.

The preceding [public-panel controls](../useful-work-boundary-20261202-17dd/README.md)
show why an optimal fit and a public evaluation cannot establish future utility.
The [existing bound-evaluation profile](../../docs/development/specs/pon/BOUND_PAIRED_EVALUATION_V3.md)
already binds original artifacts and attempted cost, while explicitly withholding
independent benefit and complete-cost claims. The missing owners cannot be replaced
by a caller asserting that this theorem's assumptions hold.

## A narrow claim that can be proved

For candidate identity j, freeze the parent, candidate, feature ABI, route policy,
target population, loss, cost boundary and practical improvement margin before
revealing its confirmation outcomes. The information F(t-1) includes all results
already exposed to any relevant candidate author, router, evaluator or affiliate.
Let X(j,t) be its next paired gain, normalized to the interval [-1,1].

The null tested here is the strong conditional statement

    E[X(j,t) | F(t-1)] <= 0 at every admitted evaluation step.

This condition is not implied by marginal zero mean, a signed row, a new event
identifier, or a hash. Independent fresh sampling under an appropriate stationary
null is one sufficient construction; the theorem itself uses the conditional
inequality. Results from an exposed public panel do not satisfy the condition
merely because the evaluator renames the panel.

Choose lambda(j,t) in [0,1] using only F(t-1), and define

    E(j,0) = 1
    E(j,t) = E(j,t-1) * (1 + lambda(j,t) * X(j,t)).

Each factor is nonnegative. Conditional expectation gives

    E[E(j,t) | F(t-1)]
      = E(j,t-1) * (1 + lambda(j,t) * E[X(j,t) | F(t-1)])
      <= E(j,t-1).

Thus the capital is a nonnegative test supermartingale. Ville's inequality
gives P(sup_t E(j,t) >= 1/alpha(j)) <= alpha(j). The threshold can be inspected
after every completed paired observation, and the run can stop for budget,
failure or success, without spending alpha again at every inspection. Stopping
is permitted; deleting an unfavorable completed observation and continuing with
its favorable peers is a different operation and is not authorized by the proof.

This is a direct application of established test-martingale methods, not a new
statistical theorem. Primary background: [Waudby-Smith and Ramdas, JRSS B 2024](https://doi.org/10.1093/jrsssb/qkad009)
and [Howard et al., Annals of Statistics 2021](https://doi.org/10.1214/20-AOS1991).
The Chain-specific admission and attribution consequences below are our derivation.

## Continuing search across Cells

Allocate candidate j a lifetime budget alpha(j)=alpha/[j(j+1)], where j starts
at one and is assigned by one actual persistent catalog. The telescoping sum
over all j is alpha. Conditional validity at candidate admission, followed by
a union bound, limits the probability that any true null in the countable
catalog ever crosses its threshold to alpha. Candidate proposals may adapt to
past information; their confirmation observations must still satisfy the stated
conditional null relative to that full information.

Rejecting the composite null that every step has nonpositive conditional mean
does not, under unrestricted nonstationarity, establish a positive future
average for the frozen model. Interpreting it as a claim about a fixed population
mean requires a separate link between that target population and the actual
sampling process, such as an appropriate constant-conditional-mean design.

No independence between different candidates is needed for this union bound.
For example, several already frozen candidates may be scored on one fresh task
if each candidate's own null remains conditionally valid. This permission does
not extend to selecting a candidate after seeing that same task's answer.
Changing model weights or the target estimand during a run does not certify the
last snapshot. A sequence of adaptive predictors and a frozen final model are
different claims and require different identities and interpretations.

Neither a new Cell, a new public key, a restart, nor a copied SQLite database
creates a new global alpha budget. Without an actual nonrewinding catalog across
the relevant controller identities, the family guarantee is not implemented.
Unknown common control and source authenticity remain open in the present repo.
This proof does not create their authority.

## Utility, cost and missing outcomes

One possible bounded score is

    X = (parent_loss - candidate_loss - kappa * cost - margin) / M,
    M = 1 + kappa * cost_max + margin,

with both losses in [0,1], cost in [0,cost_max], kappa >= 0 and margin >= 0.
Then X is in [-1,1]. This example charges the candidate's declared bounded cost;
other incremental-cost metrics need their own frozen bounds and normalization.
The arithmetic does not authenticate the losses, their causal comparability,
cost_max, customer demand or complete physical cost. Missing or unknown cost
cannot be silently replaced by zero. Observation-dependent failure or timeout
handling must be fixed in advance and justified; a timeout that preferentially
removes weak candidate outcomes invalidates a selected-survivor analysis.

If the selected loss only measures formatting, the claim concerns formatting.
If outcomes come from a narrow task distribution, the claim concerns that
distribution. Aggregate gain is not a proof of per-user nonregression or broad
foundation-model ability. Separate retention populations and additional claims
consume their own validity assumptions and error budgets. No finite observation
establishes superiority on every possible future input.

Statistical validity also does not imply useful power or a fixed completion time.
In a binary iid example with mean gain 0 < delta < 1 and constant bet
0 <= lambda < 1, expected
log-growth per observation is

    ((1+delta)/2) * log(1+lambda)
      + ((1-delta)/2) * log(1-lambda).

The maximizing lambda is delta when delta is positive. For small delta the
growth is approximately delta squared divided by two. Distinguishing tiny gains
can therefore require many genuinely new observations. Running the same tasks
for twenty hours does not supply those observations.

The main validity theorem permits lambda=1; the log-growth example uses the
open upper endpoint because a negative observation at lambda=1 has log(0).

## Exact, bounded falsification controls

Run `python3 evidence/sequential-benefit-boundary-20261202-17dd/exact_control.py`.
The script enumerates all 4,096 length-12 binary paths with rational arithmetic.
Its [retained result](RESULT.json) is a finite control of the derivation, not
the source of the theorem's unbounded-time guarantee.

The retained run took 1.180 seconds. With alpha=0.05, the exact path
probabilities are:

| Finite control | Probability of crossing a threshold |
| --- | --- |
| One fixed predictable bet, fair null | 0.00781250 |
| Bet chosen from past scores only, fair null | 0.00830078 |
| Fixed bet, negative conditional mean | 0.00024274 |
| Invalid bet chosen after the current label | 0.19384766 |
| Invalid reuse of one observation twelve times | 0.50000000 |
| Invalid full-budget reset for sixteen independent candidates | 0.11793616 |
| Sixteen independent candidates with the declared allocations | 0.00366127 |

The last row's small finite probability is not a power claim: the horizon is
only twelve and later candidates receive thresholds they cannot reach in that
horizon. The valid rows remain valid for the mathematical reasons above.

It checks fixed and past-adaptive bets under the fair null, a negative-mean
null, and the exact capital at stopping. Three negative controls deliberately
violate distinct assumptions: choosing the bet after the current label;
reidentifying one observation twelve times; and resetting the full alpha budget
for each of sixteen candidates. It also computes exact family probabilities
for sixteen independent synthetic candidates with the stated allocation.
Independence is used only for those finite probability calculations, not for
the general union-bound argument.

All data here are synthetic arithmetic. No teacher, live user, paid service,
model training, native Rust evaluator, reward transaction or production gate is
executed. A valid sequential policy addresses repeated-inspection and search
error only after the original owners supply valid outcomes. It does not turn
the public panel, numerical ridge certificate or contracted service fee into
independently demonstrated useful-learning reward.
