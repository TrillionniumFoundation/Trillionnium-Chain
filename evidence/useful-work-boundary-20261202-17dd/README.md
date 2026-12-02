# Useful-work evidence boundary: exact negative controls

This is a research observation of Chain source
`98a5b3d09ce9c55619c05ae6e72670803c33e16e` (#1058), Hepta source
`976a066054d7ced46319d8a3d60373b250a46859`, and the separately published
fixed-feature statistics stage `823068b0623b7a91e9ae1d804aaab4676911ac3e`.
It changes no runtime, signed domain, installed policy, payment or activation.
Its authority is **DENY_ALL**. It continues the sole development plan's W0,
W4 and W5 distinctions; it is not an additional qualification path.

**Finding:** an exact public-data score, or even an exactly optimal ridge
certificate, cannot establish independently useful future behavior, original
observation provenance or an additional payable benefit. The existing Chain
profiles already retain false independent/prospective/public-reward fields.
The control below demonstrates why that boundary is necessary; it does not
demonstrate an existing minting or double-payment bypass.

## Reproduce and inspect

From the repository root:

```sh
python3 evidence/useful-work-boundary-20261202-17dd/negative_control.py
```

The [script](negative_control.py) uses standard-library rational and integer
arithmetic. The [retained result](RESULT.json) records exact source hashes,
coefficients-array hashes, scope and wall time. No model was adopted, no
transaction submitted and no native Rust constructor/transaction was executed.
The ILM2 scorer and tokenizer are explicit Python translations of the pinned
source, not claimed executions of those Rust functions. Output coefficient
hashes identify arrays, not full wire artifacts. Assertion failure stops the
run; the policy content hash is pinned.

The retained execution completed in 0.221 seconds. The
[validation record](CHECKS.json) also checks all thirteen recorded Chain source
files against the exact pinned Git objects and verifies the local Markdown
links. The [original stdout](negative-control.log) is retained. No Rust sources
changed, and this evidence-only stage does not claim a new native test run.

### 1. Exact interpolation of the real installed public panel

The [installed policy](../../config/pon/model-evidence-v3.json) contains 25
rows with 257 features and class counts 3, 2, 20. Its feature matrix has exact
row rank 25: rational elimination of `X X^T` succeeds without a zero pivot,
and the script verifies `X W^T = Y` exactly for its three-class one-hot labels.
It rounds the rational interpolator at eleven explicitly disclosed scales.
The first scale attaining 25/25 is 32; its maximum absolute integer
coefficient is only 4. The frozen current/best-single/mean-merge/pooled
controls score 18/19/19/19.

This procedure deliberately uses the public evaluation labels both to build
the model and to select its quantization scale. It provides no held-out
estimate. A prospective gain cannot be recovered by describing the eleven
scales as eleven independent evaluations. Under `record`'s formula, a perfect
candidate would score 240,000 only if the actual parent also scores at most
19; this experiment did not read or change a live parent or admit a candidate.

### 2. Identical public logits, different future action

There are 32 feature columns unused by all public rows. The actual tokenizer
maps the ASCII string `cellprobe2` to feature 218 = -1 and bias feature 256 = 8.
Starting with the 25/25 classifier, model A puts coefficient -512 at class 0,
column 218; model B puts -512 at class 1, column 218. Both arrays satisfy the
ILM2 coefficient shape and range. All expert deltas and router weights are
zero, which selects the first expert using the source's tie rule.

| Observation | Model A | Model B |
| --- | --- | --- |
| All logits on every public row | Exactly identical | Exactly identical |
| Public accuracy | 25/25 | 25/25 |
| Logits on `cellprobe2` | `[512, 0, 32]` | `[0, 512, 32]` |
| New action | 0 | 1 |

This is a finite non-identifiability result: a verifier observing only the
public logits cannot distinguish these functions on the fresh input. The two
models are not claimed to minimize the same regularized objective. Their
constructor-compatible arrays are not a complete wire-admission proof.

### 3. Zero ridge residual still does not identify future truth

A separate Hepta-sized control has one non-bias feature, two action logits
and a value output. The only training input is zero, the action/value target
is `(1, 0, 0)`, the parent is zero, and lambda is 1. Only the first action's
bias is nonzero in the candidate, equal to 1/2. All quantities are exactly
Q24 representable and the integer ridge residual is exactly zero.

The training transcript, sufficient statistics, candidate and gap certificate
are identical in two worlds. On a fresh input of 1 the model chooses action
0; the unobserved correct action can be 0 in one world and 1 in the other.
Thus no function of this training certificate alone can determine which
world holds. Distributional and authenticated-evaluation assumptions could
support a statistical statement; none are supplied by the arithmetic proof.
This example avoids the separate affine-versus-truncated-inference issue:
the bias 1/2 and its inference output are both represented exactly.

### 4. A reidentified event changes statistical weight

With zero parent, bias-only target 1 and lambda 1, giving the same payload
`n` asserted distinct row IDs yields the exact optimum `w = n/(n+1)`.
The script checks `n=1` and `n=3`: the biases are respectively 1/2 and 3/4,
the empirical mean squared errors 1/4 and 1/16, and both integer residuals
are zero. The SUM-ridge objectives are 1/2 and 3/4; these are different
objectives and must not be compared as if the sample weights were unchanged.

No new information is needed to create this change. Conversely, genuinely
independent events can legitimately have identical inputs and targets.
Rejecting all equal feature vectors would therefore be incorrect. Numerical
row-ID uniqueness is necessary for merge replay safety but cannot authenticate
event origin or independence. This control does not exercise native sample
admission or assert that either dataset would authorize payment.

### 5. Repeated selection on one fixed panel

A separate binary null control has fresh accuracy 1/2 and a fixed panel of
25 independent rows. One random classifier attains at least 19 correct with
exact probability `122753/16777216`, approximately 0.7317%. For `K`
independent random prediction vectors on that same fixed panel, the chance
that at least one attains the threshold is `1-(1-p)^K`:

| K | Probability |
| --- | --- |
| 1 | 0.00731665 |
| 16 | 0.11085660 |
| 256 | 0.84740196 |

This is a finite binary null calculation, not calibration of Chain's
three-class task distribution. It concerns many candidates on one panel,
not K independently refreshed panels. It proves no unbounded online
guarantee. Public-label fitting in control 1 is stronger leakage and is not
repaired merely by counting selection trials.

## Actual evidence and money path

| Source / owner | What the code establishes | Boundary that remains |
| --- | --- | --- |
| [Hepta ridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/976a066054d7ced46319d8a3d60373b250a46859/codex-rs/hepta-neuron/src/cell_head_ridge.rs), `validate_samples`, `evaluate_holdout` | Bounded features/targets, nonzero asserted sources, unique row IDs, holdout exclusion by training row ID and input digest | A digest does not authenticate a user, original event, consent or independence; repeated adaptive evaluation is not certified |
| [Hepta update](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/976a066054d7ced46319d8a3d60373b250a46859/codex-rs/hepta-neuron/src/cell_head_update.rs) | One numerical attempt per admitted immutable dataset, retained decision, actual retention checks, DENY_ALL | Host owns durable replay and consent; source receipts remain caller assertions |
| [Published statistics](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/823068b0623b7a91e9ae1d804aaab4676911ac3e/codex-rs/hepta-neuron/src/cell_head_ridge_statistics.rs) | Exact disjoint-row sufficient-statistics merge under one parent/ABI, prior added once | No independent-source admission, networking, reward or model-quality claim |
| [Agentd evidence runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/976a066054d7ced46319d8a3d60373b250a46859/codex-rs/hepta-agentd/src/cell_evidence_runtime.rs) | Readback of an already admitted independently witnessed owner with readiness checks | Constructor checks correspondence; it explicitly does not authenticate earlier admissions or create a producer |
| [Model evidence](../../trillionnium/crates/trnm-mvcc-fee/src/model_evidence_v3.rs), `record` | Re-executes installed tasks on candidate, parent and controls; records complete counts and scope | The scope is public retrospective evidence, with independent/prospective/public-reward flags false |
| [Task windows](../../trillionnium/crates/trnm-mvcc-fee/src/model_task_windows_v1.rs) | Owner signature, source bytes, exact content hashes, row classes and cross-window/legacy content deduplication | Installed pre-genesis bytes are not a hidden future evaluation; integrity is not correct labels or independent administration |
| [Source composition V6](../../trillionnium/crates/trnm-mvcc-fee/src/model_source_composition_v6.rs) | Installed author-to-source mapping, complete aggregation before ablation/caps/rounding, source-level payee | Unknown common control is explicitly unestablished; known-source invariance is not permissionless Sybil resistance |
| [PoN executor](../../trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs), tags 8 and 9 | Release debits an existing sender budget; claim verifies its leaf, maturity, remaining funds and unused contribution claim | This is funded redistribution; public-data scoring does not turn it into independently useful-work issuance |
| [Task operation owner](../../trillionnium/crates/trnm-service-settlement/src/native_budget/task_operation_v2.rs), `Event::Payment` | Requires delivery, one payment, original funding source/output/payee and complete reserved debit/credit | A contracted service fee permits `Positive` or `NoGain`; it is not a learning-improvement bonus |
| [Native Circuit fixture](../../trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2/circuit_evaluation.rs) | Records `NoGain`, then delivered Task service payment and cold readback | Explicit assertions keep actual consumer use and learning bonus false, and chainwork 0 |
| [Budget evidence](../../trillionnium/crates/trnm-service-settlement/src/native_budget/evidence.rs) and [economics reader](../../scripts/cell_learning_business_economics.py) | Retained journal statements / structural readback; historical and current payments are not summed | Display JSON does not authenticate physical work, independent customer, external funding or live owner; no execution/payment authority is imported |
| [Intake evaluation](../../scripts/dev_intake_evaluation.py) | Candidate/freeze/source-retention/exposure-catalog commitments; unqualified result flags remain false | Original source admission and truthful complete exposure history must come from their owners |

The separate #1058 service/campaign outcome is not qualified by any of these
negative controls. A native test exit of zero, payment readback or complete
retained trace alone cannot replace the original useful-service confirmation
target or independent model evaluation.

## Duplicate credit and Sybil conclusions

Existing controls must be retained: `rel["claims"][cid]` prevents a second
claim from the same release; Task `prior.payment.is_none()` prevents a second
payment transition; V6 aggregates all known aliases of a source before
credit; task windows reject exact content reuse across their installed set.
This audit did not find or execute a bypass of those guards.

Two unknown keys under one operator can present the same transcript as two
operators controlling one key each. Without an admitted external relation
between keys and controllers, transcript verification cannot decide which
case holds. Installed source mapping makes that assumption explicit; it does
not discover unknown common control. A fresh task nonce or row ID likewise
does not establish a fresh beneficial event. Byte deduplication closes exact
replay, but different bytes, or genuinely independent identical observations,
require original event lineage and the declared policy's attribution rules.

Separate customers may legitimately buy the same service. Preventing bonus
double credit must not silently prohibit independent funded service contracts.
The key for an improvement bonus should identify the original benefit event
under its reward policy; it cannot simply be a newly chosen task nonce.

## Minimum promotion gate for the existing owners

The [sole plan](../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)
already requires candidate/baseline freeze, original B/C evaluators, retained
trials/cancellations and error control across candidate search. This observation
does not create another eligibility API or an unconnected successful stub.
The narrow missing semantic transition is **retrospective arithmetic evidence
to independently measured improvement**. Its admission must be produced by
the existing source/evaluation owners, never by a caller setting flags.

1. Bind candidate, all tuned baselines, feature ABI, metric, complete cost
   boundary and trial policy before revealing the confirmation tasks. Bind
   the actual original event lineage and source authorization, not only IDs.
2. Treat a panel used for fitting, selection or exposed ancestor candidates
   as retrospective/selection evidence. Reidentifying an account, task or
   freeze cannot erase that exposure. Existing content and exposure roots
   need the real persistent owner history across aliases and restarts.
3. Distinguish a finite preregistered catalog from adaptive online search.
   A finite correction requires valid per-trial tests; online error spending
   requires conditionally valid fresh tests and a retained global budget.
   Neither assumption is supplied by a public training-score certificate.
4. Persist the original benefit-event identity and liability reservation
   before any improvement-bonus effect. Reuse of that event is an idempotent
   readback or a rejection, even when the claimant changes task identifiers.
   Service fees, improvement bonuses and consensus credit remain separate.

The local result closes the logical implication question and provides a
small repeatable negative control. It does not close original user provenance,
independent future benefit, unknown-Sybil resistance, an online statistical
guarantee, physical cost truth, external demand, or foundation-model capability.
