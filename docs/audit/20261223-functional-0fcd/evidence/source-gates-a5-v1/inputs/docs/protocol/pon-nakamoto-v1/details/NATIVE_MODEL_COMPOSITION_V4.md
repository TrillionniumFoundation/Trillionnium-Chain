> Historical reading copy for [a5c88c2d22](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5c88c2d22a23b5a613ad8369684fb3bd09b8362/docs/protocol/pon-nakamoto-v1/details/NATIVE_MODEL_COMPOSITION_V4.md). [Original bytes](NATIVE_MODEL_COMPOSITION_V4.md.source) · SHA-256 `0cd35fd65e745dc299328ca0132bfca6d3212376063a0387f3e63ab834fe20ba`. This navigation supplement was not an input to the recorded run.

# Native integer model composition V4

Status: an explicit development successor with executable bundle derivation and
measured leave-one-out allocation. It does not establish prospective model benefit,
training provenance, independent source controllers, Shapley fairness, demand, or
mining hardness. Production and public-reward acceptance remain false.

## Context and existing owners

`--model-profile linear-factor-composition-dev-v4` selects revision14 and requires
`--evaluation-policy native-public-evaluation-dev-v1`. It supports the legacy task
profile and `consensus-maintenance-continuity-dev-v1`. Model family, network label,
parameters, evaluation plan, genesis model material and state root bind this new
profile. It is a fresh context, not an in-place migration.

The [composition policy](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5c88c2d22a23b5a613ad8369684fb3bd09b8362/config/pon/model-composition-v4.json) binds the
rules below. The exact [V3 empirical material](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5c88c2d22a23b5a613ad8369684fb3bd09b8362/config/pon/model-evidence-v3.json)
is retained:25 public retrospective source-group rows and four historical integer
controls. Its policy/task hashes also enter the new context. No new data, independent
evaluation or positive external model qualification is claimed.

M06 [composition execution](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5c88c2d22a23b5a613ad8369684fb3bd09b8362/trillionnium/crates/trnm-mvcc-fee/src/model_composition_v4.rs)
uses the existing full integer model, public evaluation, source allowance, release
and claim owners. Existing tag23 still submits ILF2, tags14/15 commit and reveal
the native empirical result, and tags8/9 publish and claim a funded release.
There is no new transaction tag, package, reward ledger, authority cache or SQL table.

The empirical arithmetic, control loading and source-map validation are shared with
[V3](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5c88c2d22a23b5a613ad8369684fb3bd09b8362/docs/protocol/pon-nakamoto-v1/details/NATIVE_MODEL_EVIDENCE_V3.md). V4 uses fresh `model-evidence-v4:` and
`model-source-v4:` state keys, `model_evidence_v4` contribution metadata, empirical
record/root-work domains and a composition record domain. Existing revision13 and
older profiles retain their rules, including V3's membership-only allocation and
standalone-positive component requirement.

## When composition becomes admissible

Tag23 does not carry a component-ID list. It admits a full, range-checked candidate
and computes its standalone empirical score, without certifying composition. A
producer can therefore store a candidate that later fails the composition gate.
Such storage consumes the existing source intake allowance. Tag8 is the first
operation carrying the complete signed ordered component/allocation list; native
execution checks composition there, before debiting the release budget or promoting
the bundle. An unrelated but accurate stored candidate cannot pass that gate.

A release must list2–4 distinct contribution IDs in strictly ascending byte order.
The bundle cannot list itself. Every component must use the bundle's actual current
parent reference, full parent artifact, family, submission round and expert slot.
No old archive or prior-parent component is substituted. Full component models are
loaded from their authenticated retained ILM2 bytes.

For common parent model `P` and complete component models `C[i]`, the one permitted
derivation is

    D = P + sum(C[i] - P).

This is a coordinate-wise exact integer operation over the complete model. It
counts a nonzero parent once. Accumulation uses checked wide integers; the final
coefficient of every full derived model must lie in[-32767,32767]. There is no
averaging, clipping, rounding, approximate reconstruction or acceptance based only
on equivalent predictions. The derived model must equal the complete submitted
bundle model in every coefficient and in its committed family.

Before accepting that derivation, execution enumerates every component subset with
at least two members and rejects it if `sum(C[i] - P)` is exactly zero in every
complete-model coefficient. There are at most11 such subsets for four components;
each checked `i64` sum contains at most four differences in[-65534,65534]. This
finite rule rejects exact cancelling groups, including a `Z` and `-Z` pair whose
individual omissions could misleadingly show positive leave-one-out gain. It does
not reject approximate cancellation or certify prediction equivalence or fairness.

The signed bundle still has to pass the existing ILF2 single-slot, rank1–2 and
checked-BA admission rules. A mathematical sum of admitted rank-two updates need
not itself be representable by that format. Such a sum has no admissible bundle
witness in this profile; native execution never silently approximates it. The
profile intentionally supports only the bounded representable subset.

## Full-bundle comparison and measured weights

The full bundle must have strictly more correct frozen rows than all of:

- Its actual current parent.
- Each of the four installed historical controls.
- Every included fresh component evaluated as its complete standalone model.

Every candidate's original native empirical digest/score is recomputed and checked
against its closed public evaluation. The normal roster, phase, conflict and timely
pre-adoption objection checks still apply. A component may have a complete native
standalone score of zero: it is only being used as a component, not independently
promoted. This exception applies only to V4 components. The complete bundle must
still pass all of the strict comparisons above.

For each listed component `i`, native execution constructs and evaluates the exact
leave-one-out full model

    D_without_i = P + sum(C[j] - P, for j != i).

Every such full model must satisfy the same ILM2 coefficient range, even when the
full bundle's coefficients fit. These are locally computed ablation models; no
producer-supplied prediction or omission score is trusted. They are not separately
admitted ILF2 candidates.

For `n` frozen rows and their exact correct counts, define

    weight[i] = floor((correct(D) - correct(D_without_i)) * 1000000 / n).

Each difference and resulting weight must be strictly positive. Here `n=25`, so a
one-row marginal is40000 without rounding loss. The supplied tag8 leaf weight must
equal the recomputed weight exactly. Standalone empirical scores are not allocation
weights. In particular, a bundle can beat every component and still be rejected if
one component has zero leave-one-out gain; this is possible with three or four
components.

This is a specified ablation rule on public frozen rows, not Shapley attribution or
a general fairness theorem. Interactions can make the sum of marginal weights differ
from the bundle's standalone or strongest-component improvement. Exact-zero subset
rejection does not prevent component splitting, coalitions, concealed common
controllers, general leave-one-out manipulation or public-data memorization.

## Funding, source caps, dust and retention

With `total = sum(weight[i])`, the existing funded ledger pays

    payout[i] = floor(budget * weight[i] / total).

Multiplication uses a wide integer before division. Tag8 commits the component ID,
payee and measured weight in each existing allocation leaf; tag9 proves that exact
leaf and records a single claim. No alternative claimant-supplied weight can change
the committed entitlement.

The unchanged installed author-to-source map and4-intake/100000-unit source-round
allowances apply in fresh V4 namespaces. Reservations aggregate the actual floored
payout amounts across all admitted aliases of a source, including earlier releases
in the same128-height round. Rejected releases do not publish partial reservations.
The funded budget may exceed the sum of floors by dust; that difference stays in the
same release, cannot be claimed through another leaf, and is refunded by the existing
deadline transition. These are development test units, not public monetary acceptance.

The existing release row embeds a `native-model-composition-record-v4` receipt with
context, parent/bundle identities, ordered component identities, complete-model
correct counts, leave-one-out artifact IDs/counts, measured weights, total,
`zero_subset_checks` and a
fresh-domain digest. It adds no separate state key or future mandatory insertion.
The4-component bound keeps the receipt and all claims within the existing value limit.
An overestimate using four claims, expired status and maximum `u64` values for every
numeric field, even the bounded counts, serializes to4057 bytes, below the4096-byte
value limit. This is a shape
bound, not an observation of successful four-component economic qualification.

The original20-height maturity,1000-height claim window, finite pre-adoption appeal
hold, candidate expiry, round-counter cleanup and256-height archive retention remain
in force. Archive/evidence cleanup can prune obsolete component model material; the
release receipt remains a commitment to the computation already checked at publication,
not a promise to retain every component forever. Historical transaction replay retains
the original admission path. Reorganization reverses composition receipts, model
promotion, reservations and claims with their branch.

When combined with revision12 continuity, normal signed admission charges all new
model/evidence/source/release keys to actual capacity. The existing archive reservation
covers each contribution's later mandatory closure. Composition adds no unreserved
mandatory state liability.

## Executable fixtures and limitations

The public positive fixture uses one perceptron pass in policy order and one pass
with that order rotated by one. Their full models score24/25 and23/25; their exact
sum scores25/25. The leave-one-out weights are80000 and40000, while their standalone
empirical scores are200000 and160000. A100001-unit release pays66667 and33333,
reserving100000 against their shared source and leaving one unit for deadline refund.
This fixture deliberately memorizes the public rows; it is evidence of the native
composition and payout rule, not prospective learning benefit.

A25/25 adopted parent saturates this fixed public metric. No later bundle can
strictly improve on it under this policy, so further model adoption stops; the
separate continuity maintenance task can still keep the ledger advancing. Testing
nonzero-parent improvement therefore requires a first genuinely adopted model with
less than25 correct rows, followed by a strictly better bundle. Changing stored
parent bytes or silently replacing the corpus is not a valid continuation.

The second native fixture first adopts an exact bundle from two21/25 components,
producing a24/25 parent. In the next submission round, two actual full components
each score23/25, so both have standalone native gain score zero against that parent.
Their exact parent-relative sum scores25/25 and each has leave-one-out weight80000.
The fixture uses the real first release as parent, closes the new signed evaluations,
adopts the second bundle, claims its funded rewards and reopens durable state.

The [native regression tests](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5c88c2d22a23b5a613ad8369684fb3bd09b8362/trillionnium/crates/trnm-pon-node/tests/model_composition_v4.rs)
cover signed admission, composition/refusal, funding, claims and branch-state behavior.
The first lifecycle includes335 admitted PNW1 packets across the main and alternate
branches through main height306. A separate770-step contiguous M06 tail reaches the
claim deadline and verifies the one-unit dust refund; it does not claim770 more
mined packets. The two-generation fixture includes204 admitted PNW1 packets. Five
negative composition scenarios use signed submissions and evaluations through
contiguous M06 heights, rather than additional mined chains. Capacity assertions
check actual keys and future archive liabilities; this is not a full-capacity stress
measurement. Growing same-block prefixes also compare complete state, receipts and
roots with fresh full execution, including rollback of rejected composition suffixes.
The module's arithmetic tests additionally check a nonzero common parent, wide
cancellation, exact-zero subset refusal and out-of-range leave-one-out models.
The four-component cancellation regression has positive apparent marginals for
every member but is refused before funding by the exact-subset rule. Test observations must retain
their actual execution status; source presence alone is not a successful native run.

```sh
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test model_composition_v4
```

### Retained known-source splitting counterexample

`same_full_bundle_admits_split_reward_redistribution_with_known_aliases` preserves
an admitted V4 counterexample. It is a test that expects the attribution weakness
to remain observable, not a claim that V4 prevents splitting. The ordinary Node
opens the development genesis state; two alternative signed M06 executions start
from that same state and advance every height from 1 through 76, using `native-public-evaluation-dev-v1`,
`consensus-maintenance-continuity-dev-v1` and `linear-factor-composition-dev-v4`.
This scope does not include ordinary Node
transaction submission, PNW1 block verification or independent History confirmation.

Let `A` and `B` be the public perceptron models above, with 24 and 23 correct rows.
The complete model `D = A + B` has 25 correct rows. The baseline uses authors 0 and
2. Split the same `A` into `(A + Z, -Z)`, assigned to authors 0 and 1, and keep the
same author 2 contribution `B`. Both author keys 0 and 1 already map to the same
installed source. `Z` changes only the two expert-zero class-bias coefficients by
`+1000` and `-1000`; all other coefficients are zero. The resulting complete model,
its artifact ID and the actual common parent are byte-identical across the two
cases. The modified components are all genuinely admitted and fully evaluated.

| Observation | Original `(A, B)` | Split `(A + Z, -Z, B)` |
| --- | --- | --- |
| Individual correct rows | 24, 23 | 2, 20, 23 |
| Correct rows after each individual omission | 23, 24 | 20, 2, 24 |
| Native allocation weights | 80000, 40000 | 200000, 920000, 40000 |
| Actual claim payments from a 100000-unit budget | 66666, 33333 | 17241, 79310, 3448 |
| Aggregate payment to the known source of authors 0 and 1 | 66666 | 96551 |
| That source's component intakes | 1 | 2 |
| Charged transaction fees to authors 0 and 1 across the transcript | 6615 | 9686 |
| Combined account increase for authors 0 and 1 after those fees | 60051 | 86865 |
| Claimed total / retained rounding dust | 99999 / 1 | 99999 / 1 |

All required exact-zero-subset checks pass: there is one baseline check and four
split checks. The combined increment `(A + Z) + (-Z) = A` is nonzero, so forbidding
an exactly cancelling subset does not rule out this construction. Every measured
individual omission harms `D`; removing `-Z` exposes an intentionally damaging
component and inflates that component's measured marginal.

The admitted split raises the source's payment by 29885 units and its combined
fixture-account balance by 26814 units after all transaction fees charged to its
two accounts. The latter is a ledger-account observation, not a full economic
profit calculation: training, search, evaluation, serving and other real-world
costs are not measured. The known-source allowances are respected, with at most
2 of 4 intakes and 96551 of 100000 reserved units. There is no source-budget bypass,
new identity admission, signature forgery, concealed-controller discovery or debit
to an unwilling payer. The separate publisher, author 3, signs and funds the release.

The counterexample assumes knowledge of the already public historical rows, control
of both admitted keys belonging to one known source, availability of the unchanged
`B` component, the required complete and truthful evaluator round, and an authorized
publisher accepting the valid assembly. It does not require forged scores, incomplete
roster closure, reordered transactions, unknown aliases or a changed corpus. The
corpus is still the same 25 rows, so saturation and prospective-efficacy limitations
remain unchanged.

A successor can close this specific **known-source repartitioning** gap by first
summing the complete parent-relative increments of every component mapped to each
installed source, then measuring omission of that entire source. In this fixture,
that proposed source-level calculation would give weights 80000 and 40000 in both
cases; this is a derived repair condition, not an implemented successor result. The complete
bundle, source aggregation, integer ranges, allocation commitment, funding, caps
and payer authorization must all be checked natively. A source's aggregate
entitlement needs an explicit authorized payee or a separately authorized internal
allocation rule. For two admitted assemblies with the same sources and complete source increments,
repartitioning an unchanged aggregate increment among one source's known aliases
must leave its total entitlement unchanged, including rounding.
Such a successor requires a fresh profile and signed/stored namespaces with exact
positive and adversarial controls; it must not rewrite historical V4 acceptance.
This condition does not resolve unknown common controllers, arbitrary semantic
model equivalence, coalition incentives, Shapley fairness or prospective data.

### Independent arithmetic and observed-state comparison

The [Python composition oracle](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5c88c2d22a23b5a613ad8369684fb3bd09b8362/formal/pon-nakamoto-v1/model_composition_oracle.py)
independently decodes and encodes complete ILM2 models, runs integer base/router/expert
inference with the prescribed ties, computes parent-relative sums and every required
zero-increment subset, and evaluates complete leave-one-out models. It also derives
native empirical/composition record bytes, allocation Merkle roots, release identities,
floor payouts, source budgets and dust. The Python subset enumeration uses combinations
instead of the Rust mask traversal. It shares only canonical wire/hash/config helpers,
not native arithmetic or native reported scores as its expected result.

The cfg(test) M06 collector and the existing native lifecycle tests optionally export
actual inputs, return values and before/after State observations to a fresh
`TRNM_MODEL_COMPOSITION_VECTORS` directory, bound to
`TRNM_MODEL_COMPOSITION_RUN_ID`. The
[comparison](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a5c88c2d22a23b5a613ad8369684fb3bd09b8362/formal/pon-nakamoto-v1/test_model_composition.py) requires the
exact thirteen files from that one run: one arithmetic collection with all42 required
named boundaries, nine release observations and three claim observations. It verifies
complete canonical records rather than accepting equal Python numeric values with
different JSON types. The second-generation parent reference and full model bytes
must equal the first generation's actual adopted release and bundle. Missing, renamed,
extra, wrong-run or wrong-category observations fail; a native supplied score or digest
is never copied into an expected record. Mutation controls also reject removed boundary
coverage and changed derivation/allocation material.

The existing full native workspace test execution can produce these observations once;
the Python comparison runs immediately afterwards. It must not substitute stored old
vectors or silently skip when the export is absent. This independent layer checks model
arithmetic and observed release/claim outcomes. It does not independently verify M05
signatures, evaluator roster closure, the ILF2 factor witness, all ledger transitions,
training provenance or future efficacy. Those premises remain explicit native or
external obligations.

Public external model efficacy, rights/provenance, concealed-source identity,
prospective datasets, independent operators, poisoning/forgetting, deployment costs,
arbitrary model composition and mining-hardness qualification remain unaccepted.
