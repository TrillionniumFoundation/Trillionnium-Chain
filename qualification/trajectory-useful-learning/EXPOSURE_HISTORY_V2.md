# Permanent source exposure across training trials

Date: 2026-12-21, America/New_York. Reviewed predecessor:
`993b3d1153fbf5150715c324f02a7aef67d61652` on the existing
`feature/chain-trace-useful-learning-20261214` continuation.

## Reproduced defect

V1 stored declared training and calibration roots only inside the pending trial.
Only challenge roots entered `exposure_roots`. A finish or abort discarded the
pending record. A subsequent candidate could therefore present a previously
declared training or calibration source as a fresh evaluation group. The durable
owner carried the incomplete inventory into the next study, including after a
restart. A valid checkpoint and an unspent trial number did not repair that
statistical error.

The original gate with four new regression methods ran 20 methods and failed
nine assertions or subtests. The retained [raw failure](exposure_history_v2_evidence/before.log)
and [source record](exposure_history_v2_evidence/before.json) include the exact
predecessor implementation and regression-test hashes. The unchanged original
16 methods passed within that failing run. These are synthetic state-transition
controls, with no observed model-quality outcome.
The [regression patch](exposure_history_v2_evidence/before-regressions.patch)
applied to that exact predecessor recreates the source of the 20-method run.

## Current transition and invariant

Let `E` be the already exposed inventory, `T` the declared training roots, and
`C` the declared calibration roots of the new reservation. Reservation first
validates the declarations and their disjointness, then requires

\[
|E\cup T\cup C|\leq \texttt{MAX\_EXPOSURE\_ROOTS}.
\]

Only after these checks does it return the new state with
`exposure_roots = sorted(E union T union C)`, the spent trial number, and the
candidate identity. Capacity refusal returns no successor and leaves the input
state unchanged. Already exposed material may be reused for training within the
declared policy; it cannot subsequently count as fresh evaluation evidence.

The invariant is that every committed declared training, calibration and
challenge identity remains exposed for the owner's lifetime. It holds initially
for the owner's prior inventory. A reservation adds `T` and `C`; challenge
admission adds both group and source identities; finish and abort retain the
inventory. The durable adapter copies that complete inventory to its global
state. Closing a study leaves it intact, and opening the next study uses that
same inventory. Thus induction over successful transitions preserves the
invariant across studies. The existing native CAS remains the linearization
point, and exact request retries do not allocate another trial. Pending V2
states are also required to contain their known training/calibration roots in
the exposure inventory before another transition can consume them.

This repairs one implementation premise of the existing conditional bounded-loss
argument. It does not establish that the declared inventory is complete, that
opaque roots identify all semantic near-duplicates, or that grouped observations
are independent. Those remain responsibilities of the actual collector and
evaluation owner. No score, confidence threshold, alpha spending rule, model
benefit or payment permission changes.

## V1 compatibility and lifetime custody

The application now uses four fresh namespaces:

| Object | Current namespace |
|---|---|
| Gate state and application commitments | `trajectory-useful-learning-research-v2` |
| Durable owner and its events | `trajectory-useful-learning-durable-owner-v2` |
| Native checkpoint application profile | `trajectory-useful-learning-checkpoint-profile-v2` |
| Immutable evidence-object domain | `trajectory-useful-learning-owner-object-v2` |

The existing CP2R/CP2S and TRNMCP02 native formats, daemon, original CAS and journal
recovery rules are unchanged. A nonempty V1 checkpoint in the same externally
pinned owner scope fails V2 profile decoding. This error is not treated as an
absent owner and cannot fall through to `initialize`. No checkpoint, journal,
object, alpha budget, exposure inventory or existing model is rewritten by that
refusal. The compatibility control constructs V1 bytes using the retained
original codec, pinned by its source hash, rather than a V2 encoder with a
relabeled result.

An old V1 ledger needs a separately reviewed migration through its original
custodian. Such a migration must recover declared sources from the complete
original reservation-event history and preserve all prior challenge exposures,
spent attempts, closed studies, allocated lifetime alpha, request identities,
and original owner lineage. Missing original history must remain a refusal.
Creating a new scope, policy or object directory does not provide a new lifetime
allowance for the same learning lineage. No migration, automatic reconstruction,
new production owner or budget reset is implemented or executed here.

## Verification scope

The corrected local gate has 22 methods, including both terminal decisions,
abort before challenge, JSON recovery, group/source relabeling, capacity refusal,
the V2 pending-state invariant and explicit V1 rejection. The local transport
suite has seven methods, including original-codec V1 profile rejection.

The native suite has 13 methods. Its new controls require the original real
checkpoint daemon and cover training/calibration exposure after abort, cold
recovery and a changed parent/study, plus the unchanged journal and objects after
a V1-to-V2 refusal. The existing application-process-death control now includes
nonempty training and calibration declarations on both sides of native CAS.
All earlier concurrency, lost-acknowledgment, request-retry, capacity and recovery
controls remain present. A missing daemon still fails explicitly; the suite has
no simulated substitute or skip path.

The new execution record is retained under
[`exposure_history_v2_evidence/`](exposure_history_v2_evidence/). Historical
V1 results remain separate. The actual desktop run passed **42 of 42 methods**
with no skips: 22 gate methods, seven transport methods and 13 real-daemon
methods, in 10.240 seconds as reported by `unittest`. The
[machine record](exposure_history_v2_evidence/native-result.json),
[complete log](exposure_history_v2_evidence/native-tests.log) and
[runtime status](exposure_history_v2_evidence/runtime-status.json) retain the
unchanged native binary, exact seven source inputs, successful exit and complete
durable output. The binary is the existing `e8fd925b` checkpoint build; this was
not a new whole-workspace build. These controls do not qualify the complete Rust
workspace, full HIA replacement, model training efficacy, independent public
evaluation, a live consensus network or production activation.
