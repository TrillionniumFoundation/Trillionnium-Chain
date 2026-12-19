# M12 generation recovery context value

[`generation_recovery_context_v3.hepta`](generation_recovery_context_v3.hepta)
ports the SHA-512 context value returned by the retained
[`NativeGenerationStoreV2::recovery_context_v3`](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2/recovery_checkpoint_v3.rs).

The exact 132-byte private input is 100 bytes of original `ConfigurationV2`
Borsh encoding, followed by the 32-byte journal identity. The configuration
consists of the original network, parameters, and genesis identifiers (32
bytes each), then the little-endian u32 maximum record count. The native
entry hashes the original NUL-terminated V3 context domain, big-endian u64
value 100, verbatim configuration, and identity. It writes exactly 64 digest
bytes on success and requires at least 133,120 disjoint scratch bytes.
Malformed extent and short spans leave the mutable spans unchanged. The
output tail and scratch beyond the required span remain untouched.

The locked original Rust witness serializes actual `ConfigurationV2` values
with Borsh and uses the random durable identities of independently created,
disposable SQLite journals. It checks context and checkpoints again after
reopening. The two HIA backends hand the resulting context into the existing
native V3 checkpoint kernel and compare to the original observations.
Synthetic nonzero counts and roots additionally exercise the composition
without representing actual journal observations.

The context kernel neither opens nor creates a journal, validates the
store's admission policy, generates an identity, validates events, decides
freshness, nor grants authority. A digest is not proof that either input
came from a durable or independently witnessed source.
