# Conditional clustered net-usefulness accounting, V2

V2 improves detection of small positive net gains while retaining the cluster,
cost, exposure and lifetime-risk rules in [V1](CLUSTERED_NET_USEFULNESS_V1.md).
The implementation is `MixtureTerms` and `MixtureEvidenceLedger` in
[dev_clustered_usefulness.py](../../scripts/dev_clustered_usefulness.py).
It adds a fresh statistical profile, not an Evaluation grant or a settlement
route. V1 remains available with its original term identities and arithmetic.

## Fixed betting can miss a positive mean indefinitely

Consider independent exact normalized scores X in {-1,+1}, with Pr(X=1)=11/20.
Their true mean is 1/10. V1's fixed bet of 1/2 gives expected log capital growth

    (11/20) log(3/2) + (9/20) log(1/2) = -0.08891042179248496.

The law of large numbers therefore makes its capital converge to zero almost
surely, despite positive mean gain. This is a power problem, not a failure of
V1's stated false-positive guarantee. For these scores,

    E[sqrt(1 + X/2)] = (11 sqrt(6) + 9 sqrt(2))/40 < 1.

Consequently the square root of V1 capital is a nonnegative supermartingale
under this positive-mean alternative. Even with an unlimited horizon,
Pr(ever crossing 40) <= 1/sqrt(40) < 1. A minimum observation count only reduces
that event. V1 is therefore not a consistent detector of all positive means.

For this binary family, positive expected log growth for the fixed bet requires
mean gain greater than 2 log(2)/log(3)-1, approximately 0.2618595071. A positive
mean alone does not imply that condition. Repeatedly resetting capital after
unfavorable outcomes would invalidate the original error guarantee and is not
an admissible remedy.

## One frozen mixture with a predictable component

Keep V1's complete-cluster lower bound L_t, frozen net margin m, cost weight rho
and complete per-arm cost cap C. Put S=1+rho*C and normalize

    X_t = (L_t-m)/(S+m).

The original interval checks imply -1 <= X_t <= 1. For seven accounts use fixed
bets lambda_j=2^(-j), j=1,...,7. The eighth account uses earlier completed
clusters only. With n=t-1 and A_n=sum_{s<=n} X_s, define

    lambda_1 = 0,
    q_t = clip(A_n/(2n), 0, 1/2),                         n > 0,
    d_t = 2**bit_length(n+1),
    lambda_t = floor(d_t*q_t)/d_t.

The dyadic floor controls exact-arithmetic denominator growth. Its error is
less than 1/d_t and tends to zero with n. It uses no current-cluster score.
Every account starts once at one and obeys

    C_(j,t) = C_(j,t-1) * (1 + lambda_(j,t)*X_t).
    M_t = (C_(1,t) + ... + C_(8,t))/8.

Only M_t is compared with 1/alpha_j. The maximum account, the best account
selected after observing results and a reset account are not valid substitutes.
All bets, weights, normalization, aggregation and quantization rules are bound
into the trial identity before evaluation. No component spends a separate copy
of the candidate's alpha allocation.

## One-sided validity under adaptive evaluation

Let F_(t-1) contain all exposed information before cluster t, including other
concurrent candidates. Membership and weighting are fixed before revealing
outcomes. Under the same conditional null as V1, E[Z_t|F_(t-1)] <= m for actual
net gain Z_t. Valid enclosing intervals give L_t <= Z_t pathwise and therefore

    E[X_t | F_(t-1)] <= 0.

Every lambda_(j,t) is F_(t-1)-measurable and lies in [0,1/2]. Each multiplier is
at least 1/2 and its conditional expectation is at most one. Thus each C_j is
a nonnegative supermartingale with initial value one. Their fixed nonnegative
weights sum to one, so M is also a nonnegative supermartingale with M_0=1.
Ville's inequality yields

    Pr(exists t: M_t >= 1/alpha_j | candidate-start history) <= alpha_j.

The minimum count, maximum count and stopping at the first crossing only
restrict the event. This theorem needs the stated conditional-mean premise;
a marginal average over a selectively sampled or drifting task population is
not sufficient. Neither hashed cluster IDs nor database transactions establish
physical sampling validity.

Candidate j retains the original allocation alpha_j=beta/[j(j+1)], made before
exposure. Conditional validity and the union bound give a lifetime error bound
at most beta. Failure, exhaustion and crashes consume their allocations. If
multiple owners or versions receive preallocated shares beta_i with
sum_i beta_i <= alpha_total, the same argument bounds their combined risk by
alpha_total. This requires externally enforced exclusive shares and histories.
Two new ledgers each configured with alpha_total do not share one global budget.

## Consistency for every positive i.i.d. conservative mean

For this claim, consider the mathematical recurrence without administrative
truncation, with i.i.d. X_t in [-1,1] and mu=E[X_t]>0. The strong law gives
A_n/n -> mu almost surely; clipping and vanishing quantization error imply
lambda_t -> mu/2 almost surely.

For lambda in [0,1/2] and x in [-1,1],

    |d log(1+lambda*x)/d lambda| <= 2.

The difference between the average log growth using lambda_t and the one using
the constant mu/2 is at most twice the Cesaro average of |lambda_t-mu/2|, hence
tends to zero. Applying the strong law to the bounded constant-bet log terms,

    log C_(8,t)/t -> g = E[log(1+(mu/2)*X)].

For |y|<=1/2, log(1+y)>=y-y^2. Since E[X^2]<=1,

    g >= mu^2/2 - (mu^2/4)*E[X^2] >= mu^2/4 > 0.

As M_t >= C_(8,t)/8, the mixture diverges almost surely and eventually exceeds
any fixed finite threshold. Its detection probability therefore tends to one.
This proof is for the mean of the conservative normalized observed score.
Positive actual utility with overly wide cost or quality intervals need not
produce a positive conservative mean. The implemented 4096-cluster limit also
allows an inconclusive result; the theorem does not guarantee finite-cap power.

## Persistence and compatibility

V1's schema and exact Terms bytes stay unchanged. V2 uses
`trnm-conditional-clustered-net-usefulness-v2`; V1 and V2 constructors reject
each other's files. No original database is migrated and no evidence or risk
frontier is reset. V2 adds one strategy-state table to its own fresh database.

The original IMMEDIATE transaction owns the complete cluster update. Its
measurements, conservative bounds, eight capitals, prior-score sum, count,
threshold state and first crossing commit together. Repeating a completed
cluster checks exact measurements and returns the retained observation. Reserve
reconciliation keeps the same trial and alpha allocation. A failure or process
exit after writing the new capital row but before commit rolls back the entire
completion, leaving the prior membership intent pending.

Observation reads use one deferred read transaction for the original trial row
and V2 strategy row, reusing an enclosing write transaction when present. This
prevents an ordinary concurrent writer from making a reader combine two
different committed states. It is not protection from whole-host rollback or a
malicious same-UID operator.

The existing native retained-panel bridge continues to select V1. Connecting it
to V2 requires an explicit new frozen experiment and exclusive risk share; this
change does not relabel already exposed panels or grant an Evaluation purpose.
All authenticity, adoption, useful-work and settlement flags remain false.

## Executed power comparison

The audit uses integer-weighted first-passage dynamic programming, absorbing a
path when it first crosses. It uses alpha_j=1/40, minimum count 20, and maximum
count 4096. At time n the fixed-account capital depends only on n and the number
k of positive signs. Each positive-bet mixture is increasing in k, permitting
an exact threshold boundary. The DP compares integer powers and never rounds
a log threshold. Independent complete-path enumeration checks short prefixes.

The table's V2 column computes the seven fixed accounts with their actual 1/8
weights. Omitting the nonnegative eighth account gives a lower bound on the
full-mixture crossing probability. It is not the exact full-mixture probability
and must not be used as an upper bound on its false-positive probability.

| Positive-sign probability | Conservative mean | Count | Original V1 crossing | V2 crossing lower bound |
| --- | --- | --- | --- | --- |
| 0.55 | 0.10 | 24 | 2.4931120% | 0.1593928% |
| 0.55 | 0.10 | 128 | 8.1364815% | 3.9249890% |
| 0.55 | 0.10 | 512 | 8.5661829% | 24.3325810% |
| 0.55 | 0.10 | 1024 | 8.5666545% | 58.7698965% |
| 0.55 | 0.10 | 2048 | 8.5666547% | 92.6345753% |
| 0.55 | 0.10 | 4096 | 8.5666547% | 99.9553870% |
| 0.525 | 0.05 | 4096 | 3.9541167% | 59.1523714% |

The mixture's initial capital split can delay short-horizon detection relative
to the single aggressive account. The comparison retains that tradeoff. It does
not establish universally higher power for every distribution and horizon.

An additional real SQLite control feeds a fixed exposed sequence of eleven
positive signs followed by nine negative signs per cycle. V1 exhausts at 4096
without crossing; the full mixture crosses at cluster 811. Cold reopen returns
identical capital and trial allocation. This is a deterministic protocol control,
not independently sampled user utility or a model-training experiment.

The independent study and exact hexadecimal probability ratios are retained in
the audit package as `study_mixture_power.py` and `power_results_v1/RESULT.json`.
The integrated source is separately checked against the frozen arithmetic and
replayed under the same exposed sequence. These observations add a local
statistical capability; release-readiness and chain security status are unchanged.

## Regression and reference

After the existing project preflight, run:

```bash
python3 -m unittest discover -s scripts -p 'test_dev_clustered_usefulness*.py' -v
```

The tests cover original V1 behavior, exact weighted rather than maximum
capital, prior-only bets, one-sided conditional validity, complete short-path
enumeration, small-mean detection, file incompatibility, consumed risk,
preallocated version shares, exact replay, incomplete membership, a concurrent
WAL writer, an injected transaction failure, and real process exits before and
during completion. They issue no payments or production adoption.

The general statistical tools are established in Waudby-Smith and Ramdas,
[Estimating means of bounded random variables by betting](https://academic.oup.com/jrsssb/article/86/1/1/7043257),
*Journal of the Royal Statistical Society Series B*, 86(1), 1-27 (2024),
doi:10.1093/jrsssb/qkad009. The explicit dyadic strategy, local persistent
integration, power counterexample and guarantees above are derived here; this
implementation does not claim invention of betting mixtures or e-processes.


## Independent retained-source review

The exact original V2 source from
`e88f40b549bc7ed5c27157279fb11ee54b516926` was executed against the
unchanged V1 and V2 tests, all 27 of which passed (actual raw output
SHA-256 `da8dbf6b478e60741f54c902b5fa65eafa5ae17196ef92f10ccccdd24e381dda`).
The unchanged V1 exact clustered study also ran on this successor
(actual output SHA-256
`6806b1b0b130dae7498df797608561785775e338a7577215b0055d930ae2aa01`),
preserving the original four rational laws and three local SQLite
cost outcomes. This is a finite local research replay and no external
authority, independent participant, economic benefit or production
qualification is inferred.
