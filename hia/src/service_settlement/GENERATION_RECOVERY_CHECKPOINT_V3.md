# M12 generation recovery checkpoint value

The private HIA kernel in [generation_recovery_checkpoint_v3.hepta](generation_recovery_checkpoint_v3.hepta)
reproduces the checked sequence and SHA-512 commitment of the retained
[Rust V3 value function](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2/recovery_checkpoint_v3.rs).
Its fixed 104-byte input is the caller-supplied 64-byte context, u64 event count
(big endian), and 32-byte event root. On success the first 72 output bytes hold
the big-endian sequence followed by the digest. The digest covers the original
48-byte domain (including NUL), context, checked sequence, and event root.
This private buffer interface does not define a new stored or signed grammar.

The kernel requires 133,120 bytes of exclusive scratch. Sequence overflow (1),
bad input extent (101), and insufficient output or scratch (102) leave both
mutable spans untouched. An internal hash refusal (103) cannot publish output.
Success (0) preserves the input, output suffix, and scratch beyond the declared
extent. The existing HIA SHA-512 implementation is reused.

The [differential test](../../tests/test_settlement_generation_recovery_checkpoint_v3.py)
compares direct and self-hosted machine code with the locked original store on
disposable databases before and after reopening, and with an independent
hash over synthetic nonzero counts and unsigned boundaries. The component does
not replay, validate, or own a journal, derive its context from configuration,
authenticate a witness, retain a rollback floor, or grant recovery authority.

The initial local native attempt (source SHA-256 `2ff291ce963f79e7d7c90f3ec7809d2d0a78652a9732ab82fdaab620a86bed3c`)
failed the original-digest assertion on both backends: the domain was staged
at the SHA-512 workspace base rather than the message base. The refusal test
passed; neither failed digest is used as qualification.
