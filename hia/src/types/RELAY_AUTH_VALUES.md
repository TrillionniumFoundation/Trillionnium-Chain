# Relay authentication value methods

`relay_auth_values.hepta` implements five unchanged `RelayAuthEnvelope` methods
from `trnm-types/src/relay.rs`: `signing_message`,
`signing_message_legacy_v0`, `payload_hash_hex`, `is_supported_type`, and
`requires_routing_fields`. The private entry executes native HIA machine code.
It does not sign or verify a signature, check replay state, authenticate a peer,
or admit an envelope to a Node. The original test-only signer is not used.

## Original bytes and ordering

The current signing message is the original UTF-8 string:

```text
TRNM_P2P_V1|chain_id|msg_type|version|task_id|session_id|seq|timestamp_ms|from|to|nonce|payload_hash
```

The legacy message preserves its separate original order and has no chain field:

```text
version|task_id|session_id|seq|timestamp_ms|msg_type|from|to|nonce|payload_hash
```

Sequence and timestamp are full unsigned 64- and 128-bit decimal integers.
The existing native decimal functions perform the conversion, including the
upper timestamp limb; no floating-point conversion or truncation occurs.
All string bytes, including empty strings, embedded NUL, `|`, combining marks
and non-ASCII Unicode, remain exactly as supplied. No normalization, escaping,
trimming, extra namespace or version eligibility check is added. These original
string functions are not an injective encoding of arbitrary delimiter-bearing
fields; this port preserves their behavior and grants no signature authority.
The supplied payload-hash string is not compared with the payload here. Raw
payload and signature bytes do not enter either signing message.

`payload_hash_hex` hashes the complete supplied raw payload with SHA-256 and
returns exactly 64 lowercase ASCII hex bytes, including the empty-payload case.
No signing domain or length prefix is added to the digest input. It uses the
shared native streaming SHA-256 functions.

Both type predicates recognize exactly `TASK_ACCEPT`, `INPUT_CHUNK`,
`RESULT_META`, `RESULT_POINTER`, `ACK`, `ERROR` and `CLOSE`, case sensitively.
They return false for every other valid UTF-8 string. The second result is
computed from that identical original closed set, as in the original methods.

## Private input and output

Every request begins with the eight bytes `RLAV0001` and a little-endian `u64`
operation: 0 current message, 1 legacy message, 2 payload hash, or 3 both type
predicates. Operation 2 consists of only that 16-byte header and the payload.
Its native profile supports at most 2 MiB of payload. The stock Direct foreign
buffer caller has a separate 1 MiB total input boundary; the maximum payload
case is executed through Selfhost's explicit wider immutable-input profile.

The other three operations use this exact 128-byte header:

| Offset | Encoding | Field |
| ---: | --- | --- |
| 0 | 8 bytes | `RLAV0001` |
| 8 | LE `u64` | Operation |
| 16 | LE `u64` | Sequence |
| 24 | LE `u128` | Timestamp |
| 40–104 | Nine LE `u64` lengths | `version`, `chain_id`, `task_id`, `session_id`, `msg_type`, `from`, `to`, `nonce`, `payload_hash` |
| 112 | LE `u64` | Raw payload extent |
| 120 | LE `u64` | Signature string extent |

After the header come the nine string byte spans in the listed order, followed
by payload bytes and the signature string bytes. The frame must consume the
loan exactly; every string, including the signature, must be valid UTF-8.
The complete envelope profile admits at most 1 MiB. It represents existing
Rust typed values, whose methods accept strings beyond the separate Serde
field bound; it is not a Serde decoder and does not claim that those values
would be accepted on the original network wire.

All operations need 1,536 scratch bytes. The SHA workspace occupies only its
existing prefix; validated field spans and the separately staged integer text
occupy the remaining private workspace. No scratch byte at or beyond 1,536
is modified. The result is a little-endian `u64` byte length followed by exactly
that many result bytes. Operation 3 writes length 2 and two Boolean bytes in
`is_supported_type`, `requires_routing_fields` order. The result suffix is
unchanged. Every refusal leaves the entire output unchanged.

| Status | Private meaning |
| ---: | --- |
| 0 | Original value method completed |
| 100 | Truncated or inconsistent frame, including trailing data |
| 101 | Incorrect magic or unsupported operation |
| 102 | Insufficient output or scratch capacity |
| 103 | Invalid UTF-8 in a typed string span |
| 104 | Internal native SHA operation refusal |
| 105 | Input exceeds the selected private profile |

These status numbers are local transport errors. The original methods are
infallible on typed inputs and do not return these error codes. Header and
operation checks precede scratch admission; complete envelope framing and
Unicode checks precede output admission. A malformed declared length is checked
against the remaining input before addition, including `u64::MAX`.

## Independent verification

`hia/tests/test_relay_auth_values.py` links the committed transport adapter
against the actual unchanged `trnm-types` RLIB built with the locked Rust
compiler. The adapter constructs the original public type and invokes the
five methods directly. It does not copy their algorithms, substitute a type,
invoke the test signer, or reconstruct expected signing messages.

Both Direct and Selfhost artifacts are executed and compared byte for byte
with the original methods. Controls cover all decimal limb boundaries,
original field ordering, excluded fields, typed strings and exact type names,
SHA block and padding boundaries, maximum private profiles, every truncation
of an ordinary frame, overflowing declared extents, invalid UTF-8, short
mutable spans and output/scratch-tail preservation. Explicit original-only
larger controls retain the distinction between a private native profile and
the unrestricted original typed functions.

The complete RelayAuthVerifier, replay and time ownership, original Serde
surfaces, authenticated Node consumption and crate retirement remain separate
migration obligations.
