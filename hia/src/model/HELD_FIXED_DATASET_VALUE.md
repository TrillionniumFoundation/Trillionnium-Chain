# Held fixed-dataset value, not Adopt or NoUpdate

`held_fixed_dataset_value.hepta` calculates the numeric value claim from
the unchanged original formal `evaluation_bundle.evaluate_bundle`. It
consumes the exact EAS1 rows emitted from the paired held prediction
bridge: labels, groups, candidate classes, and selected-reference classes.
It does not read a caller-provided metric, gate result, score, disposition,
or claimed best-case gap. It computes the two accuracies even when a
positive paired-score gate is closed.

## What the native call computes

The EAS1 wire, input validation and validation statuses are those of the
existing private paired scorer. The standalone image mirrors its eleven
unchanged validation/read/write/normalization helper definitions; a test
compares their exact source bytes. Every distinct source group contributes
equally. Every member of a group contributes equally within that group,
including nonconsecutive members. The candidate and reference accuracies,
signed difference and gap are reduced independently with GCD. Assuming 64
rows, the product of group sizes is below `3^(64/3) < 2^35`; the denominator
times number of groups is at most `64 × 2^35`. Both sums and their
difference therefore fit the checked integer types.

Result 0 writes ten LE64 words: group count; candidate numerator and
denominator; reference numerator and denominator; signed marginal
numerator and positive denominator; gap numerator and denominator; and
one if the candidate attained the empirical accuracy upper bound of one,
otherwise zero. A short output returns 102. Invalid input or insufficient
space writes nothing. On success the 80-byte prefix is the only public
modification; input, output suffix, and scratch are unchanged. This is
not generalization, circuit optimality, saved resource value, or eligibility
for a payment.

The differential reruns the source-pinned original Rust CCT trainer and
locked Int257 ordinary library and the source-pinned original formal
`control_models`, `freeze_bundle` and `evaluate_bundle` on the synthetic
model and separate held fixtures. That original formal caller materializes
its controls and selects `current` on frozen calibration; the test confirms
its predictions agree with both original Rust and the two stock HIA
engines for the admitted typed observations. The HIA path uses actual
CCT model/report bytes, the native ordinary reader, true held predictions,
and the native EAS1 handoff. The result's marginal also equals the
independently emitted native paired-assessor marginal. Synthetic full
original bundle IDs are distinct one-to-one spellings of the bounded
native IDs; native HIA does not claim equality of partition-digest bytes,
calibration lock verification, or authority.

## Why there is no original-score-to-adoption conversion

- `formal/pon-nakamoto-v1/evaluation_bundle.py::evaluate_bundle` returns
  `primary`, three `marginal` results and a fixed-dataset value claim.
  It unconditionally returns `public_reward_eligible=false`,
  `ordinary_hepta_entry=false`, and `independent_accepted=false`.
  `evaluation.assess` independently forces future-window observation and
  public reward to false. These metrics are not a disposition input.
- `formal/pon-nakamoto-v1/upgrade_policy.py::UpgradePolicy.evaluate`
  takes five models' per-cluster utility and separately complete costs,
  fixed sample size, distinct cluster/content digest observations, original
  future heights, a verified owner receipt and the current parent. It
  constructs per-control e-values with exact costs and a prior attempt
  allowance. Even passing is only `conditional-evaluation-eligible`, with
  further canary gates; it never converts EAS1 or empirical accuracy to an
  Adopt receipt.
- The retained DA Rust `cell/adoption/store.rs` journal takes an explicit
  action with local serving metadata; it does not derive training
  NoUpdate or demonstrated improvement. Original Hepta readback's
  Selection/NoUpdate follows original stage receipts. The retained
  SmolLM qualified/rejected experiments are separate binary-output
  evaluations under a different locked model and owner context, not a
  reusable threshold for these Int257 held rows.

A meaningful next policy qualification requires the original owner-bound
disposition inputs and authentic mapping from held observations to that
owner's protocol, with actual independent evaluation and complete costs
where demanded. No authority, native selection, durable commit, restart,
or production mutation is inferred or implemented here.

    python3 -B -m unittest -v hia.tests.test_held_fixed_dataset_value
