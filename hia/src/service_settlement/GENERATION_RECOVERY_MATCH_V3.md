# M12 single-call recovery-head value comparison

[generation_recovery_match_v3.hepta](generation_recovery_match_v3.hepta) composes
the [HIA context](GENERATION_RECOVERY_CONTEXT_V3.md) and
[checkpoint](GENERATION_RECOVERY_CHECKPOINT_V3.md) calculations in one native
call. The original Rust comparison lives in
[check_recovery_expected_v3](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2/recovery_checkpoint_v3.rs).
There is no host-supplied intermediate digest or accept flag.

The exact 244-byte input is canonical configuration and journal identity
(132 bytes), followed by the big-endian event count (8), validated event root
(32), and independently supplied expected point (72). The caller owns these
inputs and provides 133,120 bytes of scratch and at least 72 output bytes.
A match (status 0) publishes the original big-endian sequence and root;
overflow (1), mismatch (2), malformed extent (101), short capacity (102), or
internal hash refusal (103) publishes nothing. Overflow and framing/capacity
refusals also preserve scratch. Expected-point authentication and any time or
transaction binding remain the caller's separate obligations; no active fence,
replay or owner state is created.

The [test suite](../../tests/test_settlement_generation_recovery_context_v3.py)
compares both native emitters against actual original disposable journals and
synthetic originals, and checks changed config, journal identity, sequence,
root and expectation bytes. An initial Core type refusal correctly rejected a
mutable-source copy into output; explicit private loads/stores publish only
after a successful full comparison.
