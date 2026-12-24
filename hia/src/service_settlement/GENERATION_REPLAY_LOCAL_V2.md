# M12 local generation journal reducer

[generation_replay_local_v2.hepta](generation_replay_local_v2.hepta) implements
the three no-anchor branches of original
[State::apply](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs):
BindJob, Failure and Cancel. It uses the same immutable raw event for framing,
the record lookup identity and any selected value. The original provider
identity comparison includes byte extent and Unicode control characters.
The reducer preserves original lookup and semantic refusal order, including
unknown-resource accounting and the settlement boundary for cancellation.

The private frame has a 129-byte caller-held record projection followed by
the original canonical Borsh event. Byte 0 holds the existing record, intent,
job, verification, failure, cancel and settlement bits (bits 0 through 6).
The remaining prefix is four 32-byte fields: record ID, provider namespace,
operation and request digest. It is not a new journal format. The caller must
supply the own-store record from the same validated replay. On success the first
9 output bytes carry updated flags followed by two little-endian u32s selecting
the exact typed value to retain from the immutable input. Refusals preserve
the output; scratch is unused. Semantic refusals 1 through 6 map to original
Unknown, Provider Identity, Job Replay, Terminal Replay, Unknown Full
Reservation and Cancel Too Late. Private 101 and 102 indicate bad frame and
short output.

The [locked original differential](../../tests/test_settlement_generation_replay_local_v2.py)
runs the retained State::apply body byte for byte with private in-memory fixtures,
compares each selected value exactly and checks the native codec accepts the
same borrowed successful event. It does not replace record lookup, the durable
state store, payment, an authenticated transaction, or the five anchored and
other original replay stages. Both native backends are required. An initial
duplicate SSA name failed Core admission before any test result; separate
framing and job bound names corrected it.
The first differential build also lacked `CARGO_MANIFEST_DIR` for Borsh
derive; the adapter now supplies the unchanged original crate location.
