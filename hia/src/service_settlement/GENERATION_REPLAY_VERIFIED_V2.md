# M12 typed Verified replay

[`generation_replay_verified_v2.hepta`](generation_replay_verified_v2.hepta)
ports the `Event::Verified` branch of the retained
[`State::apply`](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs).
It applies the original configuration/anchor, record, clock-domain,
original-deadline and verification-fence checks in order. It then binds the
verdict to the record's original header, artifacts, journal, work, image and
verifier values, exact required profile and SDK, a nonzero owned-execution
evidence digest, and all four unsigned resource limits. Like `State::apply`,
it does not independently check raw receipt bytes or perform proof execution.

The private immutable frame contains:

| Bytes (exclusive end) | Input |
| --- | --- |
| 0–96 | Projected network, parameters and genesis identifiers, 32 bytes each. |
| 96–273 | Prior-anchor presence (0/1) and 176 original Borsh bytes; payload ignored when absent. |
| 273–306 | Selected record flags (bits 0–6: present, intent, job, verified, failure, cancel, settlement) and 32-byte record key. |
| 306–875 | Exact original 569-byte Borsh generation statement of that record. |
| 875–end | Exact original Borsh Verified event, at most 16,384 bytes. |

Success writes a 217-byte candidate: updated record flags, 176-byte event
anchor, 32-byte event record ID, and the original verdict's offset and
length (two little-endian u32s) within the same loan. Output tail and all
scratch bytes are preserved; refusal publishes nothing. The statuses are
private framing (101), insufficient output (102), native context (1),
stale anchor (2), missing record (3), clock domain (4), original deadline
(5), verification fence (6), and full verdict binding (7).

The locked Rust witness executes the exact retained `State::apply`
against typed projected states. Both native backends also hand validated
Borsh input from the native codec into this reducer. The verdict fixtures
are not original durable or otherwise externally authenticated proof
observations. The input projection must come from the same held replay
owner. This component does not verify the projection, maintain the SQLite
owner, execute, verify or authorize generation proofs, or activate any
operational path.
