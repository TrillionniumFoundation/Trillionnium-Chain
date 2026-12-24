# Trajectory learning: paired episode evidence

See the [24 December evidence index](RESEARCH_ROUND3.md) for the current exclusion set, independent numerical checks, receipt experiments and open conditions.

Research continuation of the [existing development plan](../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
Audit date: 2026-12-14, America/New_York. Baseline:
`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`.

See [the 2026-12-24 per-action replay and admission benchmark](CELL_PANEL.md)
for the cross-repository panel, negative results and native test limitations.

The current reference and durable application profiles are V2. The
[exposure-history correction](EXPOSURE_HISTORY_V2.md), dated 2026-12-21,
retains declared training and calibration sources across every terminal outcome
and later study. Existing V1 owners are refused without initialization or a
budget reset; no historical ledger migration has been performed.

This directory implements a missing, small statistical component for learning from
authorized observable agent trajectories. It supplies pure state transitions and
reproducible arithmetic. The existing Hepta owner retains disclosure, persistence,
evaluation, selection, installation and withdrawal responsibility. It does not add
a second trainer, model registry or payment ledger. The subsequent
[durable owner adapter](DURABLE_OWNER.md) uses the existing native checkpoint CAS
for this statistical lifecycle, with immutable evidence objects, cross-plan
lifetime budgets, exact request retries and real-process recovery controls. It
does not replace the ordinary Hepta execution/selection/install owners.

## What the reference implementation does

1. `reserve_trial` freezes a complete candidate, parent, model semantics, references,
   strata, thresholds and resource caps. It consumes the next trial number before
   the evaluator selects/discloses the challenge. Candidate and known update
   identities cannot be multiplied by changing a root-work alias. Declared
   training and calibration identities enter the permanent exposure inventory
   at that same reservation, before any challenge, within its existing capacity.
2. `admit_challenge` consumes the complete group/exposure identities after candidate
   freeze. Training, calibration, prior challenges and repeated source aliases
   cannot count as fresh groups. The owner must persist this state before releasing
   prompts, labels or scores. A pending challenge cannot be replaced.
3. `finish_trial` checks one bounded paired loss per declared group and reference,
   all required strata and complete resource measurements. It returns
   `EligibleForOwnerReview` only when every statistical and resource gate passes.
   Complete observations that fail a gate return `NoUpdate` and retain the actual
   frozen parent identity.
4. `abort_trial` records incomplete or failed execution separately. It retains the
   spent trial number, candidate identities and any disclosed groups. An incomplete
   observation is not converted into a successful no-update experiment.

Every transition checks an independently supplied expected state digest. Returned
states are JSON compatible. The caller must atomically persist the proposed state
and its complete evidence under the existing durable owner, advance its trusted
head, and prevent rollback or duplicate application across hosts. Merely hashing a
submitted state does not establish that it is the current owner head. This module
does not implement that durable owner or a network consensus protocol. The
separate [checkpoint adapter](checkpoint_owner.py) now supplies a concrete native
CAS-backed owner for this reference state. Its full contract and external recovery
custody requirements are in [DURABLE_OWNER.md](DURABLE_OWNER.md).

## Frozen model and data identities

`family_root` identifies the compatible encoder/base, tensor inventory, dtype,
normalization, tokenizer and declared update family. `semantics_root` additionally
pins observation/action schemas, loss aggregation, numeric conventions, group
construction, task outcome meaning and resource measurement procedure.
`parent_root`, every `reference_root` and `candidate_root` identify complete
reproducible releases: base, numeric head/adapter values, router, active experts,
graph, loader and runtime profile. A head file hash alone cannot stand in for a
complete candidate when routing or preprocessing changes.

The immutable reference roster includes the actually installed parent and all
preregistered strong controls. A control selected on calibration is frozen before
the challenge. Both the candidate and controls run on the same groups, with the
same declared serving conditions. Missing output is handled by the frozen loss
policy; it cannot silently remove a difficult group from the denominator.

`group_root` identifies one independent sampling unit, such as a whole session or
a larger user/template/source cluster. `exposure_root` detects a repeated exact
source under a renamed group. Tokens and consecutive actions in one session are
not independent samples. The collector must form the appropriate larger cluster
when sessions share a user, task template, repository or other common cause.
Identity checks cannot discover hidden correlation or semantic near-duplicates.
Use owner-issued opaque identifiers or privacy-preserving commitments; raw hashes
of low-entropy private prompts are unsuitable public identifiers.

The update key excludes author identity and root-work alias:

\[
K=H(\text{family},\text{parent},\text{owner-pinned update digest}).
\]

The same complete candidate or known update cannot reenter this study with a new
alias. For the existing integer BA family, the artifact owner can supply the
[existing exact normal form](../../trillionnium/crates/trnm-verification-profiles/src/exact_integer_linear_v1.rs).
For arbitrary neural models, a byte digest is only a byte identity. Unknown common
controllers, perturbed copies and general functional equivalence are not solved.
There is no claim of permissionless Sybil resistance or fair economic attribution.

## Conditional statistical guarantee

Let a frozen study have total false-acceptance budget `delta`, and let `K` be the
number of reference/stratum comparisons. Attempt `t` receives, per comparison,

\[
\alpha_{t,k}=\frac{\delta}{K\,t(t+1)}.
\]

On one comparison, the paired group difference is

\[
D_g=\ell_{\rm reference}(g)-\ell_{\rm candidate}(g)\in[-1,1],
\qquad
L_{t,k}=\bar D-\sqrt{\frac{2\log(1/\alpha_{t,k})}{n}}.
\]

Losses are supplied as integers between 0 and 1,000,000. Each group has equal
weight, regardless of how many tokens it contains. The decision requires
`L > minimum_gain` for every comparison. Nonnegative floors require improvement;
a negative floor expresses the preregistered noninferiority tolerance of a
retention cohort. A high target-task score cannot compensate for a failed old-task
cohort or exceeded memory/latency limit.

**Assumptions.** Conditional on all past information, the current candidate,
references, cohort construction, loss rule, thresholds and resource limits are
fixed before the current fresh challenge is disclosed. Within a comparison, the
group observations are independent, bounded, and representative of its declared
target distribution. A common conditional mean gives the population interpretation;
without identical distributions the bound concerns the average of their expected
differences. Observed scores come from actual executions under the frozen policy.
The same owner carries the trial budget across related authors, retries and restarts.

For independent variables in `[-1,1]`, the one-sided bounded-difference inequality
gives `P(mean(D)-E[mean(D)] >= epsilon | past) <= exp(-n epsilon²/2)`.
Substituting the displayed radius bounds a false lower-bound assertion by
`alpha[t,k]`. Taking conditional expectations allows candidates to adapt to past
trials. The union bound then gives

\[
\Pr(\text{any false assertion in any attempt})
\le\sum_{t\ge1}\sum_{k=1}^{K}\alpha_{t,k}
=\delta\sum_{t\ge1}\left(\frac1t-\frac1{t+1}\right)=\delta.
\]

The proof needs no independence between different comparisons. It does need the
within-comparison group assumption and the complete adaptive trial accounting.
Repeatedly querying the same holdout, resetting study identities, omitting failed
trials or treating tokens as independent invalidates the stated guarantee.
Statistical significance also does not imply economically positive net value.

This budget covers one frozen plan and parent. Calling `initial_state` for a new
parent or plan does not create a new lifetime error allowance. The existing owner
must allocate study-level budgets across successive plans, for example
`delta[s] = delta_lifetime / (s*(s+1))`, then use the displayed trial allocation
inside plan `s`. The two sums are at most `delta_lifetime`. Reusing a 5% budget for
every new parent cannot be described as a 5% lifetime guarantee. The reference's
integer-parts-per-million budget has a finite smallest positive allocation; an
owner must stop when its approved budget cannot be represented. It must not round
a requested allowance upward or start another identity to obtain fresh budget.

`paired_lower_bound` uses 64-digit decimal arithmetic with an upward-rounded radius
and downward-rounded mean/lower bound. Decisions use that bound, not a rounded
display score or an ordinary floating-point comparison. This remains an offline
Python reference rather than a new consensus numeric format.

The distribution-free bound is deliberately conservative. To resolve a true gain
of approximately `g` against a zero threshold, even an ideal observed mean near
`g` needs `n > 2 log(1/alpha)/g²`. With `alpha=0.00625` and `g=0.02`, this is more
than 25,375 independent groups. Large token counts inside a few sessions do not
remove this sample requirement. A preregistered variance-aware successor can be
more efficient; it needs its own proof and exact transition contract.

## Resource constraints and valid dispositions

Required measurements have separate dimensions: training/evaluation CPU
nanoseconds, serving p95 nanoseconds, transferred/resident bytes and retained
byte-seconds. Each is compared with its own fixed cap. They are never added to
accuracy or to one another. The semantics commitment fixes measurement populations,
warm/cold conditions, instrumentation, storage horizon and treatment of failures.
The reference validates completeness and arithmetic, not the authenticity of
these counters. Zero means an explicitly measured zero; missing, nonfinite or
Boolean values reject as incomplete/invalid input.

`EligibleForOwnerReview` is a statistical report. It leaves `execution_authenticated`,
`independence_authenticated`, `reward_authorized`, `consensus_work_admitted` and
`production_activation` false. The existing owner still checks data/export rights,
current withdrawal, complete artifact availability, independent evaluation,
behavioral checks, release compatibility, local resource authority and actual
installation/readback. An abort remains an abort; a complete weak/costly update
remains `NoUpdate`; neither creates an improving-model count.

The existing [model operations acceptance relation](../../docs/protocol/pon-nakamoto-v1/details/MODEL_OPERATIONS_ACCEPTANCE_V1.md)
and [exposure history](../../formal/pon-nakamoto-v1/model_window_history.py) already
define the relevant owner boundaries. This component contributes explicit paired
episode statistics to that design. It is not wired into their public or native
admission path by this change.

## Reproduction and evidence

Run the original pure statistical controls from the repository root, using Python
3.11 or later:

```sh
bash scripts/project-preflight.sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s qualification/trajectory-useful-learning -p 'test_useful_learning_gate.py' -v
```

The finite suite covers candidate-before-challenge ordering, fixed references and
semantics, paired arithmetic and alpha spending, old-task retention, complete cost
caps, episode/source deduplication, exposure overlap, interrupted attempts, JSON
state readback, stale heads, bounded trial consumption and terminal replay.
Its losses and resource counters are explicitly synthetic fixtures. Passing these
original pure controls does not measure a real model, a live owner CAS or independent decentralized use.
See [the repository audit](REPOSITORY_AUDIT.md) for the existing implementation and
the remaining path to a complete system.

The [durable owner controls](DURABLE_OWNER.md#reproduction) separately build and
execute the real native checkpoint daemon. They add actual CAS, concurrent-writer,
lost-response, process-death and explicit cold-recovery observations. The native
suite requires the actual binary and cannot silently substitute a mock or skip.
It retains false model-efficacy, execution-authentication, independent-evaluation,
reward and production-activation claims.
The [recorded desktop run](durable_owner_evidence/run_002/result.json) passed all
33 controls, including 11 native controls; the earlier local Unix-bind refusal is
preserved separately in [run_001](durable_owner_evidence/run_001/result.json).

The separate [HIA numerical bridge](HIA_BRIDGE.md) executes the original candidate's
native QRR1 residual kernel against a real Rust ridge-head fit. Its 14 numerical
controls and exact objective-gap calculation are recorded separately from these
statistical fixtures. Neither set of observations grants a learning, reward,
publication or production-use permission.

The subsequent [HRV1 full-head verification](HIA_FULL_HEAD.md) extends the bounded
action residual calculation to 1–64 features plus bias and 1–16 actions in a
separate HIA namespace. Its actual native run covers 82 cases and 21,735 accepted
coordinates, including all 39 coordinates of the saved 12-feature Rust example.
It retains the original QRR1 evidence and explicitly states the borrowed-buffer,
matrix-origin and PSD assumptions. It remains an arithmetic research component.
