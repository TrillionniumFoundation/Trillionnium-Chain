# PoN rewards, conservation and free public intelligence

Status: economic design; no token launch, price, yield, demand or sustainability claim.
Owners M12/M10; inputs M11, custody M09; clients M14 and local Hepta owners.

## E1. Three reward responsibilities

Mining secures fresh ledger history. Its branch-local block subsidy/fee payout follows
valid work and maturity, not model rank or validator stake. Model commons rewards pay
for independently measured improvements actually adopted in a reproducible release.
Service payments compensate approved inference, evaluation, storage and composition
work. A contributor can earn model rewards without mining or hosting; an author going
offline must not remove public parameters or require all inference to call that author.

Genesis/profile must define the asset, atomic unit, finite emission/supply rule,
block-subsidy schedule, maturity, fee allocation, treasury/model/service budgets,
rounding, dust, vesting and maximum liabilities. The reproducible experimental profile fixes valueless test units, subsidy1000,
halving100000, maturity20 and exact command fees in [L1](details/LEDGER_WIRE.md).
No market price or production launch allocation is asserted; production activation stays disabled.
No new votes, consumption-derived weights or slashable-bond ceiling select PoN blocks.
Application service collateral is allowed only under its own explicit contract.

## E2. Exact accounting and reorg

For each asset, sources equal live escrow plus paid services plus refunds plus defined
fee/penalty transfers. Authorized new issuance is accounted once separately from escrow.
Balances and accumulators use checked integers, not floats. Model and inference budget
reservations, reward maturity and spent/nullifier state belong to branch-specific state.

TentativeReward -> MatureClaimable -> Claimed is reverted with the branch when reorged.
A local external payout is NOT undone by reverting SQL rows. Such payouts require the
external-effect protocol, a risk/collateral policy and reconciliation; automatic blind
reissuance after reorg is forbidden. A confirmation threshold never makes a valid deeper
reorg impossible. Header depth and cumulative work are both reported at claim time.

Invalid proofs receive no mining reward. Stale blocks have no active-chain subsidy.
Their useful parameter artifacts can still be assessed on the surviving chain without
relabeling stale mining work as new work. Same contribution lineage/round/budget cannot
pay twice. The canonical chain determines entitlement; off-chain historical delivery
and authorization facts remain separately durable across reorganizations.

## E3. Contribution attribution and finite release budget

For locked reference M, plan pi and admitted contribution set S, define evaluation
value V_pi(M(S)) from declared metrics and serving resources. Compatibility, consent,
safety and authority are hard feasibility checks, not compensable utility weights.
Marginal or sampled-Shapley-like attribution is an estimate with explicit uncertainty,
not a proof of fairness, truth or Sybil resistance. Recomposition/training recipes and
budgets must be equal across compared cases.

A release has reserved budget B. Unlock P in [0,B] according to the preregistered
whole-model improvement rule; no adequate improvement means P=0. For nonnegative
accepted scores s_i, allocate floor(P*s_i/sum(s)); residual atomic units are retained
by the named budget, not minted or assigned via iteration order. A later version may
specify deterministic remainder allocation. A failed/undefined score cannot authorize
payment. Future-window validation can unlock only its already reserved tranche.

Parents, organs and cells share ONE root-work contribution budget. Splitting one expert
into many cells, aliases or accounts must not multiply that budget. Record root_work_id,
accepted version, contribution component and nullifier. Upstream shared weights do not
earn an unbounded hereditary royalty by default; lineage is provenance, not permanent
liability. Exact duplicates can be caught by digest; perturbations and controller
clusters need additional declared tests and independent economic review.

## E4. Challenge and failure treatment

Fraud dispositions require objectively specified evidence or a separately labelled
business arbitration profile. Timeout, low quality, reviewer disagreement or training
nonconvergence is not double signing. Ordinary PoW fork mining is not a PoCO double-vote
offense. Challenge deposits/costs, appeal limits and due-service budgets must be fixed
before admitting obligations. Late evidence cannot silently edit a past valid block;
apply its contract's future task/reward/adoption disposition on the current branch.

Free benchmark access must not expose a permanent reward oracle for unlimited adaptive
search. Bound submissions/evaluation spend, rotate lawful held-out/future tasks, test
copied models and split identities, and disclose remaining collusion assumptions.
No evaluator cartel may exclude an otherwise valid miner or rewrite chainwork.

## E5. Free basic use with a real resource budget

PublicModelAccess permits download/use under a checked public policy. Hosted inference
uses a PublicInferenceBudget sponsored by the network/community or explicitly funded
services. A free request atomically reserves quota and finite provider capacity before
execution; queue pressure yields an honest delay/rejection, never unlimited debt.

    free inference + evaluation + model rewards + reserved future obligations
        <= funded usable budget + separately accounted committed in-kind resources

Do not add token-denominated balances and GPU-hours without a fixed conversion contract.
Token issuance is not physical GPU supply or guaranteed purchasing power. Base access
can be free without promising unlimited hosted capacity. Contribution credits can add
quota, but anonymous new users need not first contribute a model. Anti-abuse controls
and identity assumptions are explicit; an account id does not prove one human.

Meter a root request once, attribute resource use across experts rather than duplicating
shared-base charges, and bind request/payout identities. Sponsor/provider self-traffic,
reciprocal requests, feedback farming and Sybil quota amplification are explicit tests.
Training/export consent is separate from accepting free service.

## E6. Resource and cost observability

Report useful adopted improvement per training/evaluation/serving resource, proof
overhead, actual utilization, free-tier acceptance/queue tails, independent provider
concentration, treasury runway in its declared unit and unfunded obligations. Separate
failed work, stale mining, unreused artifacts and useful contractions. Do not equate
matrix FLOPs, parameter uploads, rewards emitted or token activity with useful AI.

[Exact evaluated-score publication, bounded claims and prepaid free-use rules](details/LEDGER_WIRE.md)
are executable. [The controlled real-model campaign](details/MODEL_EVALUATION.md) binds
actual artifacts/observations to these transitions without claiming independent economics.

## Evaluation ordering: frozen revision3 behavior and successor contracts

Revision3 freezes the minimum of the first two eligible development attestations.
For eligible scores (10,100,100), admitting the low score in the first pair yields10;
admitting the two high scores first yields100. Nodes still agree on a given ordered
block: this is producer-controlled reward ordering, not nondeterministic execution.
The new native owner executes the SAME revision3 rule. It does not silently repair it
by changing aggregation, receipts, historical roots or already bound evaluation objects.

Before a successor policy can be admitted, M10/M11/M12 must specify one intake identity,
commit/reveal deadlines, admitted evaluator set, complete-set closing rule, deterministic
aggregation, missing/revoked/conflicting evidence treatment, bounded dispute deposits and
resolution/expiry. Closing by a fixed complete set or deadline separates arrival order
from set choice; it does not itself remove censorship or collusion. An absent evaluator
must result in its declared no-adoption/refund outcome, not an invented positive score.
Permuting the same complete admitted set must preserve result, allocation and root.
A changed evidence set must be reported as different, not called order-independent.

Copied or reparameterized deltas and split identities require an explicit root-work
budget plus tested functional/provenance policy; a new digest alone is insufficient.
Disputes distinguish invalid bytes/signatures, reproducible evaluation errors, private
attestation disagreement and business arbitration. A timeout or failed learning run is
not objectively proven fraud. Late dispositions affect permitted current obligations,
never retrospectively change the validity of historical work. This successor remains
implementation/review work; no native-node or source-equality flag grants it acceptance.

The current native/reference counterexample
`NativeExecutionTests.test_revision3_first_pair_is_order_sensitive_and_late_third_rejects`
executes all six eligible-score permutations at 1/2/4/8 workers. The first pairs produce
10 or 100; a third attestation after status becomes evaluated rejects STATE. This is a
retained economic defect, not an order-independent successor claimed as complete.
`test_exact_artifact_copy_across_authors_does_not_gain_second_intake` verifies existing
exact-content duplicate rejection across authors. Functional equivalence, perturbations
and identity splitting remain different obligations; no file-hash rule solves them.

The explicitly selected [native public evaluation](details/PUBLIC_EVALUATION_LIFECYCLE.md)
successor now implements the frozen complete-roster commit/reveal round. The further
[native model evidence V3](details/NATIVE_MODEL_EVIDENCE_V3.md) profile recomputes its
bounded integer empirical score and strongest controls, rejects invented reveal
scores/digests, caps actual reserved payouts across known source aliases, and refuses
publication under a timely unresolved participant objection. Historical revision3
above is unchanged. Neither successor certifies public evaluator independence,
prospective model benefit, semantic novelty, fair marginal attribution or sustainable
hosted inference funding.

V3 allocation roots commit to eligible contribution membership. They do not prove
that the submitted bundle was computed from those components, or that any component
caused its empirical gain. The bundle and each allocation contribution must beat
their parent and the frozen historical controls; the bundle need not beat every
newly submitted component. Composition correctness, complementary benefit and causal
reward attribution remain separate unaccepted properties.

The explicitly selected [native composition V4](details/NATIVE_MODEL_COMPOSITION_V4.md)
successor makes one bounded rule executable: tag8 must derive the exact full bundle
from2–4 same-parent component deltas, beat parent/frozen controls/every component,
and recompute positive leave-one-out gains as the committed allocation weights.
A component can have zero standalone gain when its ablation gain is positive; only
the full bundle is promoted. Payouts remain funded integer floors, source caps
reserve their actual amounts, and rounding dust follows the existing deadline refund.
This closes the specified native derivation/ablation-weight gap for representable
integer bundles. It does not certify Shapley fairness, concealed-source independence,
arbitrary model composition or future model benefit. V3 retains its original rules.

The retained V4 test
`same_full_bundle_admits_split_reward_redistribution_with_known_aliases` makes one
remaining weakness concrete: repartitioning one admitted source's unchanged
aggregate delta can change its paid share. With the same complete bundle and
unchanged author 2 component, `(A, B)` pays the source of authors 0/1 66666 units;
`(A + Z, -Z, B)` pays it 96551 from the same authorized 100000-unit budget. Actual
claims, all transaction fees charged to those two accounts and known-source quotas
are checked. Their combined account increase after those fees rises by 26814 units;
real-world training and operating costs are not measured. The 4-intake and
100000-unit source caps remain enforced.

This is a counterexample to decomposition-invariant attribution, not a cap bypass,
forgery, unauthorized payer debit or independently governed public-network result.
The [exact construction and successor conditions](details/NATIVE_MODEL_COMPOSITION_V4.md#retained-known-source-splitting-counterexample)
preserve the public 25-row corpus, the existing profile and the source map. A fresh
successor would need source-level aggregation, omission and entitlement before an
explicit authorized internal allocation; identifying unknown common controllers
and obtaining prospective evaluation remain separate obligations. A passing
regression means that the counterexample was reproduced, not that the economic
weakness was repaired or public economic security was qualified.

## Existing V6 successors and the exact source-partition boundary

The preceding successor requirement describes the retained V4 policy. Two
separately selected development V6 profiles now implement source-level
aggregation. They do not modify V4, upgrade the default profile or qualify
public economic security.

| Profile | Implemented allocation boundary |
| --- | --- |
| [Revision 17 source settlement](../../../trillionnium/crates/trnm-mvcc-fee/src/model_composition_v6.rs), [policy](../../../config/pon/model-composition-v6.json) | Aggregate complete parent-relative updates by installed source before source omission, positive-part valuation, one source-level floor and remaining-cap application. Divide each resulting gross source entitlement internally among its signed contribution owners. |
| [Revision 18 full-source composition](../../../trillionnium/crates/trnm-mvcc-fee/src/model_source_composition_v6.rs), [policy](../../../config/pon/model-source-composition-v6.json) | Evaluate complete source aggregates and complete leave-source-out models. Allocate one positive leaf to the smallest contribution ID owned by the installed source's authorized payee; all other leaves of that source have zero weight. The original release owner retains funding, source caps, claims, maturity and refunds. |

These profiles have distinct signed contexts, policies and state records.
The maintained revision 17 policy admits one to four components; revision 18
requires two to four components and two to four sources, within each profile's
existing exact model and admission rules. The installed author-to-source and
source-to-payee maps are explicit assumptions;
they do not discover unknown common control.

A limited invariant follows from the implemented arithmetic. Fix the profile,
parent model $M$, source roster and installed identity map, evaluation tasks and
policy, release context, budget and relevant starting source-cap state. Consider
two representations that both pass admission and all required exact-arithmetic
and model-representability checks. If each source has the same complete
parent-relative update
$\Delta_s=\sum_{i\in s}(M_i-M)$, then both representations derive the same
complete model $M+\sum_s\Delta_s$, source-only models $M+\Delta_s$, and
source-omission models $M+\sum_{t\ne s}\Delta_t$. Deterministic evaluation
therefore gives the same source weights and gross source entitlements under
the fixed profile. Revision 17 applies
$\min(\mathrm{remaining\ cap}_s,\lfloor B w_s/\sum_t w_t\rfloor)$
once per source, with a zero-total-weight refund; an admitted revision 18
release applies its one source floor through the authorized representative
leaf. The premise excludes intermediate clipping; failed evaluation is
rejected rather than assigned zero utility.

This statement does not equate admission outcomes for arbitrary partitions,
component identities, internal allocation roots, transaction fees or net
profit. It does not prove unknown-source Sybil resistance, coalition-proof
incentives, truthful contribution, Shapley fairness or future model benefit.

The [retained exact-C observation](../../../evidence/chain-source-composition-v6-20261112-6478/README.md)
identifies execution commit `b5c193ad6695bd883c0554da3bc9365364bb4478`
and tree `9c62b7aa114f1f3cf68b8136b75de3ccb64c0490`. Its original signed-M06
V6 observation used 2, 3 and 4 total components: the same known source received
66,666 gross in every case, the other source received 33,333, and one unit
remained as refund dust. After that source's actual transaction fees, its net
was 60,051, 56,980 and 53,941 respectively. This is a finite historical
partition/funding observation, not a new execution on the current source,
an adversarial cost lower bound or a public economic-security certificate.

That evidence retains the old V4 failure. Its nonzero-parent V6 control is a
derivation unit test; a complete second-generation signed funding/claim/refund
trace remains open. The cold-reopen observation leaves the current model
unadopted. A complete PNW1 release/adoption chain, independent future-task
benefit and unknown-controller attribution remain unqualified. All existing
HOLD and false production/public-reward qualifications remain unchanged.
