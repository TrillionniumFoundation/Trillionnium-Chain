# M12 Prepare replay projection

[generation_replay_prepare_v2.hepta](generation_replay_prepare_v2.hepta) ports
the original Prepare branch of
[State::apply](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs).
It matches network/parameters/genesis, prior anchor freshness, statement and
resource rules, monotonic clock domain and interval, duplicate record and task
keys, capacity, and the original funding/height binding in that order. The
original Borsh statement ID is computed by the existing HIA event codec helper,
not supplied by the caller. Both unchanged old IDs and old Task keys are
checked over the complete provided roster.

The private input is the original 866-byte Prepare event, 100 bytes of Borsh
configuration, one prior-anchor presence byte, 176 prior-anchor bytes, and a
little-endian u32 roster count followed by that many pairs of 32-byte record
and Task IDs (maximum 4,096). The caller owns this projection from one replay.
It is not a wire format or substitute for an authenticated durable map.
Success publishes the 32-byte new record ID, the 32-byte task ID and the
176-byte new anchor. Statuses 1–7 correspond to original context, stale anchor,
statement, clock domain, deadline, replay and funding refusals. Private 101
applies to invalid framing, 102 to insufficient output or scratch, and 103 to
an internal hash refusal. All refusals leave output untouched; scratch must
contain at least 1,264 bytes.

The [locked original test](../../tests/test_settlement_generation_replay_prepare_v2.py)
uses actual Prepare events from two cold-reopened journals, exact retained
State::apply bytes and maximum private roster controls. The projection still
requires durable ownership and a source of the original Task/funding context.

The same suite passes the native Prepare candidate into the native Intent and
BindJob stages for both complete histories, retaining only the original
immutable selected fields. The Rust journal and its cold readback remain the
durable oracle.
