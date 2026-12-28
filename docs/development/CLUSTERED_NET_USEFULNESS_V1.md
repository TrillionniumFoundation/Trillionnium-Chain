# Conditional clustered net-usefulness accounting, V1

This is a development research component in the existing M11 evaluation scope.
It extends the conditional sequential certificate already retained in
[Hepta's fixed research revision](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e22832c0e0dae1d6a97022d18d0047d42b6dd55a/qualification/decentralized_learning_20261206/sequential_usefulness/CONDITIONAL_CERTIFICATE.zh-CN.md).
It does not create a second production learning/task owner. The local SQLite
file stores statistical experiment intents, consumed challenges and evidence;
there is no Node, M12, payment, adoption, permission or FinalUse call.

## Remaining defect in the direct trajectory-count interpretation

The prior certificate is valid under a conditional-mean null for each evidence
update. Many turns from one user/session can have arbitrary dependence. Giving
each turn its own evidence multiplier does not make that condition true. More
users, Cells, keys or hashes do not prove statistical or economic independence.

The new component admits a complete ordered cluster before any of its outcomes
are revealed. It accepts all its members together, averages their net scores,
and applies one evidence multiplier. This permits arbitrary dependence within
the cluster. Across clusters, a valid sampling/conditional-mean premise remains
necessary. A cluster can represent an independently sampled user's complete
frozen task window, but the strings in this local program do not authenticate
that user or ensure correct partitioning. Repeated windows from the same user
do not become independent merely by changing their identifiers.

The statistical target is equal-cluster mean utility. Equal-task or
population-frequency utility is a different estimand and needs a separately
frozen sampling/weighting contract. Dropping long or unfavorable user windows
after observing outcomes is not allowed by the premise.

## Quality and complete-cost interval calculation

For every member, parent and candidate losses lie in [0,1], and the declared
complete per-arm costs lie in [0,C]. The cost scalarization weight rho >= 0,
cost units, complete pipeline scope, failure policy and requested net margin
m >= 0 are frozen with the system identities. The program never guesses that
unobserved costs are zero or that missing evaluations succeeded.

Suppose valid enclosing intervals are supplied for both losses and both costs.
The lower and upper bounds on that member's actual net improvement are

    L = parent_loss_lower - candidate_loss_upper
        - rho * (candidate_cost_upper - parent_cost_lower)
    U = parent_loss_upper - candidate_loss_lower
        - rho * (candidate_cost_lower - parent_cost_upper).

For a cluster, average its complete member L and U values. Then actual mean
net improvement Z is in [Lbar,Ubar], itself contained in [-S,S], with
S = 1 + rho*C. If no finite valid upper bound is available for a necessary cost
component, this profile has no admissible finite measurement. A finite declared
cap is an assumption; it does not prove that a process, descendant tree, GPU,
network, evaluator or storage expense was physically bounded by that cap.

The existing owned-process CPU measurement does not automatically supply this
complete-cost interval. In particular, metadata admission, model preparation,
training, failed candidates, communication, grading, storage and verification
cannot disappear from the comparison by narrowing the accounting scope.
Amortization requires a predeclared deployment horizon and comparable parent
allocation; the present component does not choose either one for the caller.

## Conditional theorem and numerical implementation

Let F_(t-1) contain the full history visible before cluster t is sampled. Its
membership and weighting rules are fixed before any of that cluster's outcomes
are revealed. Under H0, assume E[Z_t | F_(t-1)] <= m for every t. Because
Lbar_t <= Z_t pathwise, E[Lbar_t | F_(t-1)] <= m. With fixed lambda = 1/2,

    M_0 = 1
    M_t = M_(t-1) * (1 + lambda*(Lbar_t-m)/(S+m)).

Since Lbar_t >= -S, the multiplier is nonnegative; its conditional expectation
is at most one. M is therefore a nonnegative supermartingale. Ville's inequality
gives Pr(exists t: M_t >= 1/alpha_j) <= alpha_j. Waiting for the frozen minimum
cluster count and imposing a maximum count only restrict the crossing event.
An exhausted trial is inconclusive, not proof of no benefit.

Adaptive candidate j receives alpha_j = alpha_total/[j(j+1)] before any of its
challenges are revealed. The conditional validity premise must hold relative
to all relevant global history, including other concurrent candidates. The
union bound yields lifetime familywise error at most alpha_total, without
requiring tests to be mutually independent. Allocation is not refunded for
failure, abstention, crashes or inconclusive results. A new candidate cannot
learn from previously exposed labels and then call them fresh challenges.

All arithmetic and threshold comparisons use Python Fraction, with bounded
input numerators/denominators, at most 64 members per cluster and at most 4096
clusters per trial. Persisted ratios use signed hexadecimal numerator and
positive hexadecimal denominator strings. This avoids Python's decimal
conversion digit ceiling for long exact products. These source-level bounds
are not a benchmark of production capacity.

## Implemented local state and limits

[The implementation](../../scripts/dev_clustered_usefulness.py) does the following:

- Reserves a trial's immutable complete-system/loss/sampling identities and alpha
  allocation in an IMMEDIATE SQLite transaction. Reconciliation returns the same
  allocation instead of issuing another one.
- Commits the complete ordered member roster before a completion. Only one
  unresolved cluster per trial is allowed, so a late unfavorable cluster cannot
  be skipped by completing a later favorable one first.
- Rejects reused member identifiers across trials and conflicting cluster
  identities. This is exact-identifier exposure protection, not semantic
  deduplication, authenticated participation or Sybil resistance.
- Atomically persists the complete measurement, conservative bounds, exact
  wealth, sample count and terminal state. Exact replay is idempotent after cold
  reopen; changed outcomes refuse.
- Emits a conditional research observation whose permission, authenticity,
  adoption, useful-work and settlement fields are all false.

SQLite FULL synchronous commits and real process-exit/reopen controls cover
ordinary local crash recovery. Same-UID malicious mutation, copying another
ledger, rollback of the entire host or omission of external trials are not
prevented. The required persistent risk owner must eventually join the existing
authoritative operation/revocation frontiers. This research file cannot be
promoted into such an authority by accepting an unsigned JSON flag.

## Executed counterexamples and controls

[The exact study](../../scripts/study_clustered_usefulness.py) uses 24 independent
fair-sign clusters and gives every member of a cluster the same sign. Thus the
true mean improvement is zero. The nominal first-candidate alpha is 1/40 and
the minimum evidence-update count is 20. The exact first-passage probabilities
are:

| Multipliers per independent cluster | False crossing probability |
| --- | ---: |
| One, the valid cluster rule | 4067/524288 = 0.7757186890% |
| Four correlated trajectories treated as independent | 4867655/16777216 = 29.0134847164% |
| Eight correlated trajectories treated as independent | 4013471/8388608 = 47.8443026543% |
| Sixty-four correlated trajectories treated as independent | 2941717/4194304 = 70.1359987259% |

An independent exhaustive enumerator checks all 256 paths of each eight-cluster
prefix for the four cases. The finite experiment validates the implementation;
the conditional theorem above supplies the infinite-time guarantee.

Three actual SQLite streams use quality gain one and actual extra cost one
under rho=1. Incorrectly declaring zero cost crosses at the twentieth cluster.
Supplying the actual cost or a valid enclosing [0,1] cost interval leaves exact
wealth one through all 24 clusters. This exposes the missing-cost failure mode;
it does not authenticate any real cost source.

The 12-method local regression includes a real child process that commits a
pending cluster and exits with code 77, followed by cold reopen and completion.
Other controls cover complete membership, duplicate/replayed exposure,
retained risk allocations, cost interval direction, uncertainty, terminal
states, exact arithmetic, nonfinite/Boolean inputs and two SQLite connections.
There are no model fits, model forwards, real independent users or payments.
The first study attempt retained its TypeError from passing two display strings
to Fraction; the corrected assertion converts them to integers and uses a new
output directory. No failed attempt was relabeled as success.

## Reproduction

From the repository root, run the existing project preflight, then:

```bash
python3 -m unittest discover -s scripts -p test_dev_clustered_usefulness.py -v
python3 scripts/study_clustered_usefulness.py --output /an/unused/output/directory
```

The output records exact source SHA-256 values, the fixed protocol, exact
probabilities, actual local database outcomes, process CPU and wall time.
The primary statistical reference is
[Waudby-Smith and Ramdas, Estimating means of bounded random variables by betting](https://arxiv.org/abs/2010.09686).
The cost/cluster specialization and its trust boundary are derived here.

## Independent retained-source review

The original branch was reviewed at
`7631cbb721d000f7b3990d0bdf4ac813df0eaadd`. The three original research scripts were independently replayed byte-for-byte.
The retained current module has since advanced to the additive [V2 source](CLUSTERED_NET_USEFULNESS_V2.md); the original V1 source identity remains in the ancestor and its V1 study/tests are unchanged. A fresh standalone run on those exact files
passed all 12 original tests (raw output SHA-256
`0c82a9b6c910dd462116191ccd6eff4a490a85b70e55b1ba8aa394a7e7a076ba`).
The original exact study executed separately with fresh SQLite stores
and reproduced the four rational crossing probabilities above, all four
256-path enumeration checks, and the omitted/complete/enclosing cost
outcomes (fresh output SHA-256
`49fe5f3172dda6febc84710329e139266293f0db0ce2ccd63744ca531a890b3f`).

The original evidence, including the first failed study attempt, archived
source variant without the explicit ratio-encoding observation label,
old SQLite databases and original logs, is retained in that historical
commit only. No raw historical data is installed by this source restoration,
and the fresh results do not qualify the original historical host or any
production system. All source authority boundaries above remain unchanged.
