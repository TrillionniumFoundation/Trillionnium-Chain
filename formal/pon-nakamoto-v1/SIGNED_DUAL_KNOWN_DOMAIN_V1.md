# Signed-dual known-domain bridge and conditional utility

Date: 2026-12-08 UTC. Chain base: `68b9154d8453d595886419862410b368f656ec36`
(draft PR #1083). Producer base: `888d2235616b92b0a8d39b834eca68b414ba2bdb`
plus the producer's 39 hashed changed/new files in the retained source manifest.

**Result:** the producer's actual consecutive gen1/gen2 artifacts now enter an
explicit Chain signed-dual numerical profile and the existing native fixed process
owner. All 15 original rows agree. The real retained-panel owner rejects the
known-input overlap. No Evaluation purpose, independent future holdout, useful-work
payment, complete training-cost claim, or consensus activation is established.

## 1. Why a new profile is required

The original `trnm-hepta-cell-head-pair-replay-v1` binds the earlier sparse ActionHead
identity ABI. The producer here uses signed numeric Q24 identity features, another
domain-separated encoder, and an eleven-field binding tuple. Relabeling this
artifact as the old profile was actually rejected with `HEAD_IDENTITY_COORDINATES`.

The new `trnm-hepta-cell-head-signed-dual-pair-replay-v1` selects only this explicit
ABI. It retains canonical artifact/pair decoding, same-cell consecutive generation,
exact source/encoder/action order and artifact/head digests, immutable auxiliary
rows/threshold, bounded signed arithmetic, and the existing process/panel fences.
“Signed” denotes signed numeric coordinates; it does not mean a cryptographic
authorization or an authenticated claim about who trained the model.

The numerical kernel accumulates `bias * Q24 + sum(feature * weight)` in checked
i128 and divides the entire accumulator once, toward zero. It does not compute
`trunc(dot / Q24) + bias`. Outputs use the declared lowest-index argmax and explicit
uncertainty abstention; this profile does not silently inherit unique-max rules.

The embedded Python adapter also required an explicit profile allowlist change.
With the same nine test groups, the old adapter had eight passes and one error
`HEAD_OWNED_PAIR_FIELDS`; the new adapter passes all nine. Unknown profile versions,
nonstring aliases, label fields and authority fields remain rejected. The native
owned-target suite passes 45 tests; its one child-only harness entry is deliberately
ignored as a standalone test and is invoked by the parent process-exit test.

## 2. Fixed identity and exact source provenance

| Object | SHA-256 |
| --- | --- |
| Original parent canonical bytes, 1046 B | `2f9994d995a81079a885af40dc1e315b50b62d537ea0e5c0be1c5ee9254c8742` |
| Original child canonical bytes, 1046 B | `df4073304bc15d456997e6305aa9eb300cc5a9ab4dee357259323b04a70d4765` |
| Original 15-row producer domain | `aa34e66422f222c6372311e83fd37e18a6f309ac7f2221fce9c10754e76274ae` |
| New exact signed-dual pair bytes | `8f01d3298f6908d4a77076c97c92e1315934d2414ac64b231ceb1802ef257bd1` |
| Final Chain native ELF, 219643832 B | `1f065a3ef7d385ac872755c36d75d2a2e7ba0a1c31d5ddb39619ff93cf5d2a38` |
| Final embedded process adapter | `f4121b806972c0a1666d49d93840f276e3126dd66caf21c6bf7b5bee1df7c5da` |

The upstream run used a Mach-O arm64 image, not this Linux ELF. The retained upstream
runtime identity pins that separate image and source manifest. Chain reads the
original model bytes; it does not claim a cross-process transfer of the original
Current/Memory permission. There was one Current owner and two original Memory
policies under the same experimental controller, not two new independent users.

## 3. Finite-domain proposition and proof

Let D be exactly the declared typed10 abstraction: consent in {pending, granted,
denied}, crossed with the five permitted stage/validation pairs below. Its feature
vector has one Q24 coordinate for consent, one for stage and one for validation.
It has exactly 15 distinct feature vectors.

| Stage | Validation | Granted-consent label |
| --- | --- | --- |
| start | None | A |
| snapshot_ready | None | B |
| validated | False | F |
| validated | True | C |
| committed | True | E |

For all stages, the frozen label is D under pending consent and F under denied
consent. These are the same previously exposed labels used by the producer's
eight constraints plus seven protected states. This is a declared abstraction;
the proof does not assert every possible real agent state maps faithfully into D.

Let a_p(x), a_c(x) be the exact native parent and child actions, y(x) the frozen
label, and delta(x) = 1[a_c(x)=y(x)] - 1[a_p(x)=y(x)].
The independently recountable exact integer computation and actual fixed-owner
native output give:

| Retained rows | Count | delta |
| --- | ---: | ---: |
| typed-next:3, :5, :11, :12, :14 | 5 | 1 |
| Every other row | 10 | 0 |
| Negative rows | 0 | -1 |

All parent/child logits match the original producer rows. Parent correctness is
10/15 and child correctness 15/15. All 15 rows, including all ten NoGain rows,
remain in the evidence. The eight fitted constraints are not eight action gains:
three already had the correct action but insufficient requested margin.

For any distribution pi supported on this exact D, linearity gives
E_pi[delta] = pi({3,5,11,12,14}) >= 0. Equality holds when future probability mass
on those five corrected states is zero; strict improvement requires positive
mass. The proof is exhaustive enumeration plus a finite weighted sum, requiring
no train/test independence assumption. It proves a property of the already
exposed finite function, not future generalization, label truth or causal utility.

A counterexample to unconditional positive utility is pi concentrated on the
granted states: delta is zero while any nonzero deployment/evaluation cost remains.
For an input outside D, even the nonnegative delta conclusion does not follow.

State-level correctness is also not a complete agent episode success rate. A
future semantic model's four-patch head may be called repeatedly while the
six-action agent tests, repairs and retries. Those visits are endogenous to its
policy and are not new independent future samples. Any future usefulness trial
must use paired complete episodes, retain all retries and costs, and grade the
whole outcome under an independently frozen episode verifier.

## 4. Conditional net utility, with the actual cost boundary

If a correct action has a justified fixed incremental value v, N future requests
really follow pi on D, and incremental per-request cost is c(x), then the
conditional comparison to continuing the same already-trained parent is:

`Delta U_N = N * (v * pi({3,5,11,12,14}) - E_pi[c]) - C_update - C_publication - C_evaluation.`

This is an algebraic condition, not a measured positive result. Values v, pi and N
are not estimated by the constructed domain. The actual observations include:

| Observed scope | CPU / wall |
| --- | --- |
| Final fixed owned child, including collector wait4 and reaped descendants | 419580000 CPU ns; 644470194 wall ns |
| Final six outer native CLI commands, including preparation, overlap refusal, run, history, duplicate refusal and inspect | 33.593210 child CPU s; 34667687869 summed wall ns |
| Byte-identical single-link runtime installation | 516144983 CPU ns; 530796857 wall ns |
| Original producer command, retained from its own receipt | 36.252705 child CPU s; 46.3467209 wall s, including compilation |

The child scope excludes caller preparation and GPU. It is nested inside the
outer run and must not be added again as disjoint cost. The 1-second CPU ceiling
applies to the owned process scope; it is not a cap on the full task tree.
The large debug ELF is repeatedly hashed by the unchanged identity guard, so
outer preparation/verification dominates this particular run.

Historical parent training and teacher-generation cost are unavailable. The
retired-unobserved Runtime launch `1a253d0bfb7-e37d-1a54e` also retains unknown
historical execution and cost. Its future original launch was fenced; historical
effects were not proved absent. Unknown is not zero. All recorded failed attempts
and compile/format/adapter trials remain in the evidence archive and can be added
to a specified experiment-wide accounting scope, but no complete end-to-end
quality-cost ratio can be computed from these records.

Common historical costs can cancel only in an explicitly incremental comparison
with the same already-existing parent and labels. They cannot be canceled to
claim a complete teacher-versus-student or backpropagation-versus-editing advantage.

## 5. Actual negative and failure controls

The final trial uses the real native retained-panel API with all 15 vectors listed
in `known_input_digests`. One row is placed in the wire's nominal “future” partition
solely to test overlap refusal. The result is
`DENSE_EVAL_KNOWN_FUTURE_INPUT`; neither PANEL.json nor the retained-panel directory
is created. The experiment does not rename this row into a new holdout.

A second actual prepare with a repeated vector and distinct request ID returns
`DENSE_EVAL_REPEATED_EFFECTIVE_INPUT` before target creation. Cold replay after
successful computation returns only `HISTORICAL_ONLY`. The final fresh numerical
output is explicitly `FRESH_UNQUALIFIED_COMPUTATION`, with no declared label grade;
M12 completion, delivery and payment remain absent and the reservation stays
unsettled.

Earlier observations are preserved, not overwritten:

1. Old unsigned profile: `HEAD_IDENTITY_COORDINATES`.
2. Cargo's hardlinked output image: `HEAD_LIVE_FILE_ALIAS`. A byte-identical
   single-link installed image was used; the alias guard was not weakened.
3. Unknown Runtime launch: original identity retired and future launch fenced;
   historical outcome and cost still unknown, original request never replayed.
4. First installed signed run: Python adapter rejects `HEAD_OWNED_PAIR_FIELDS`.
   Its durable Running state remains unresolved. Actual replay returns historical
   data and does not relaunch computation.
5. Fixed adapter/new image/new target: successful 15-row numerical output,
   known-overlap and duplicate refusals, and history-only replay.

## 6. Consensus and usefulness boundary

This closes exact producer-ABI interoperability and the tested fixed-owner
numerical path over D. It does not make observed execution equivalent to useful
work, consensus chainwork, unforgeable training contribution, or Sybil-resistant
reward. Repeating a known finite function can consume real CPU with zero future
utility. Two worlds can have byte-identical execution receipts while future
request distribution or action value differs, so the receipts alone cannot
identify net utility.

All 13 joint consensus obligations remain OPEN / HOLD_NO_GO. Source-map checks
remain declared-scope integrity checks; this new example/fixture family has its
own byte manifest and is not falsely presented as part of an older PQ roster.
The existing complete-delivery sub-obligation remains only the bounded local
BEP52 service construction in its separate note.

Evidence: `evidence/signed-dual-owner-pair-20261208-7846/`.
The finite checker verifies the full 15-vector enumeration, exact logits,
untrimmed categories and actual overlap/history boundaries from pinned artifacts
and the retained native result. It grants no fresh runtime authority.
