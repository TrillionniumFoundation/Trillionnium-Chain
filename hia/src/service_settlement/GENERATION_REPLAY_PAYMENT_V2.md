# M12 historical payment observation replay

[generation_replay_payment_v2.hepta](generation_replay_payment_v2.hepta)
reproduces the original Payment branch of
[State::apply](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs).
It checks the exact anchor rule, record, verification, cancellation, empty
prior payment, matching settlement operation, source, subject, beneficiary,
gross escrow debit and beneficiary credit in original order. It emits a
candidate historical observation, not a payment, monetary effect, or proof
that the source is current.

The private 764-byte frame holds the original 354-byte Payment event, 96
configuration identity bytes, prior-anchor presence and 176 prior-anchor
bytes, one record-flags byte, four 32-byte values (record ID, task ID,
provider, settlement operation), and the u64 little-endian whole obligation.
The record comes from the same original replay. Its identity must already
have been derived from the immutable statement at Prepare; this kernel checks
both event ID and subject against that bound record identity. The high flag
bit records that a previous payment exists. On success the first 217 output
bytes hold new flags, event anchor, record ID and two little-endian u32
selection words for the exact original observation in the input. All
refusals leave output and scratch untouched. Codes 1–5 correspond to original
context, staleness, missing record, fence and canonical payment binding.
Private 101 and 102 are framing and capacity refusals.

The [differential](../../tests/test_settlement_generation_replay_payment_v2.py)
uses the exact retained Rust State::apply body with controlled typed replay
fixtures, comparing candidate values and errors on the two native backends.
There is no live TaskSettle execution or financial authority in these tests.
