# Relay authentication field preflight

`relay_auth_preflight.hepta` implements the complete reachable behavior of
`RelayAuthVerifier::verify_envelope_fields` for all four public original
constructors. It consumes a typed-envelope test frame and returns a field
preflight status. Both the direct and selfhost emitters execute the HIA
implementation as native machine code.

A zero result is only a successful field preflight. This method does not verify
the payload digest, signature, clock, sequence history, nonce history, or replay
capacity. It cannot authorize a relay message. The output buffer is unchanged
for every result; no verified-envelope object or authority token is published.
No signature callback, caller authentication flag, or replay-state mutation is
accepted by this interface.

## Original behavior retained

The source of truth is
`trillionnium/crates/trnm-types/src/relay.rs`. The private field method is called
unchanged in the Rust comparison process through a read-only accessor attached
after inclusion of the complete original file. The adapter uses the actual
locked `trnm-types`, `serde`, and `sha2` artifacts selected from Cargo's resolved
dependency graph and build messages. The original module's crate-level envelope
hash dependency delegates to the real `trnm-types` hash function after an exact
field conversion. There are no successful replacement callbacks or extracted
copies of the predicate in the reference.

Constructor mode 1 represents `for_chain`, which binds an exact expected chain
string. Modes 0, 2, and 3 represent `strict`, `legacy_compatible`, and `new`.
The original `legacy_compatible` constructor deliberately behaves as `strict`
and ignores its expected-chain argument. All four constructors reject the
legacy version. With a current supported envelope, the three unbound
constructors return the original missing-chain error.

The original check order is preserved:

1. Current version and supported message type.
2. Nonempty canonical chain, configured chain identity, and byte-exact equality.
3. Nonempty canonical session and nonzero sequence.
4. Task, session, message type, sender, receiver, nonce, and payload hash, in
   that order. Each field is checked for nonempty canonical text and a pipe
   delimiter before its byte-length bound.
5. Payload byte bound, then signature byte bound.
6. Chain pipe delimiter.
7. Exactly 64 lowercase hexadecimal payload-hash bytes.

Canonical text means equality with Rust's Unicode `str::trim`, not an
ASCII-space approximation. Internal whitespace, interior NUL bytes, and
non-whitespace Unicode characters remain accepted when the original method
accepts them. Every supported original message type requires routing fields.

This is a typed method, not the Serde wire decoder. In particular, the original
field method places no 256-byte bound on `chain_id`, and its signature bound is
256 bytes even though the separate wire decoder permits 512. The HIA method
preserves those distinctions. The payload-hash check validates text shape only;
a well-shaped hash of different payload bytes still passes this one method.

## Private frame

The frame namespace is `RLPF0001`. All integers use little-endian encoding.
The entry point is `f0(readbuf input, mutbuf output, mutbuf scratch) -> u32`.
The complete input must be at most 3 MiB. Scratch must contain at least 256
bytes. Only the first 176 scratch bytes may change, and output may be empty.

| Offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | 8 | `RLPF0001` magic |
| 8 | 8 | Constructor mode: 0 strict, 1 for chain, 2 legacy compatible, 3 new |
| 16 | 8 | Envelope sequence |
| 24 | 16 | Envelope timestamp, retained but unused by this field method |
| 40 | 72 | Nine string lengths in the order listed below |
| 112 | 8 | Payload byte length |
| 120 | 8 | Signature string byte length |
| 128 | 8 | Expected-chain string byte length |
| 136 | 8 | Reserved, must be zero |
| 144 | variable | Nine strings, payload bytes, signature string, expected-chain string |

The nine strings are `version`, `chain_id`, `task_id`, `session_id`, `msg_type`,
`from`, `to`, `nonce`, and `payload_hash`. All strings, including the signature
and expected-chain argument, must be valid UTF-8. The expected-chain transport
string is parsed for every mode, but only mode 1 uses it as configuration.
The complete frame is validated before invoking field semantics. Lengths are
checked against the remaining extent before offsets are added, and trailing
bytes are refused.

This private input bound is narrower than arbitrary Rust heap values. The
tests compare accepted profiles with the original method and also demonstrate
that an original value beyond 3 MiB can pass while HIA returns its explicit
profile refusal. The selfhost fixture opts into a larger read-only input loan
to execute the full 2 MiB payload and 3 MiB frame boundaries. The direct test
wrapper's input loan remains at most 1 MiB; the original and both native
emitters are compared throughout that common range.

## Status codes

The status preserves the original error class and field identity. It does not
serialize the original error's display string or allocate a copy of diagnostic
values.

| Code | Result |
| --- | --- |
| 0 | Field preflight passed |
| 1 | `BadVersion` |
| 2 | `UnsupportedType` |
| 4 | `ChainMismatch` |
| 5 | `PayloadHashMismatch` for noncanonical hash text |
| 11 | Missing or noncanonical `chain_id` |
| 12 | Missing or noncanonical `session_id` |
| 13 | Missing `seq` |
| 14 | Missing or noncanonical `task_id` |
| 15 | Missing or noncanonical `msg_type` |
| 16 | Missing or noncanonical `from` |
| 17 | Missing or noncanonical `to` |
| 18 | Missing or noncanonical `nonce` |
| 19 | Missing or noncanonical `payload_hash` |
| 21–27 | Oversized task, session, message type, sender, receiver, nonce, payload hash, respectively |
| 28 | Oversized payload |
| 29 | Oversized signature |
| 100 | Incomplete or inconsistent private frame |
| 101 | Unsupported magic, constructor mode, or nonzero reserved word |
| 102 | Scratch shorter than 256 bytes |
| 103 | Malformed UTF-8 |
| 105 | Private frame exceeds 3 MiB |

The original supported-type check makes message-type codes 15 and 23
unreachable through the current constructors and supported type set. They are
reserved translations of the corresponding original field errors rather than
new admission paths.

## Verification

`test_relay_auth_preflight.py` compares real native execution with the
unchanged original method. Coverage includes all constructors and message
types, exact chain binding, the complete Unicode whitespace set, non-whitespace
controls, multibyte byte-length limits, simultaneous faults in original error
order, the intentionally late chain delimiter check, signature limits, and the
full payload bound. Seeded typed mutations exercise mixed errors. Malformed
frames, overlarge length words, invalid UTF-8, short scratch, and unchanged
output are checked separately from typed Rust comparisons.

The tests deliberately show that an unverified signature, wrong payload
digest, arbitrary timestamp, and repeated envelope can pass field preflight.
Those observations prevent this pure method from being mislabeled as a
complete `RelayAuthVerifier`, ingress authority, or replay owner.
