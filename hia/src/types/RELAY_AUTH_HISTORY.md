# Finite native Relay verification histories

`relay_auth_history.hepta` executes complete bounded histories of the active
original `RelayAuthVerifier::verify_with_fresh_time` state machine. The entry
creates both replay maps in private HIA-owned heap buffers, uses an actual
classical Ed25519 callback, and retains those maps between envelopes in the
same invocation. It begins from empty state and never imports a caller-supplied
map, replay count, checkpoint, signature verdict, or checked-envelope flag.

This is a finite history consumer. State exists inside one `f0` invocation and
is destroyed on return. It is not a persistent daemon, a static standalone ELF
service, a durable replay log, or a Node integration. The qualification worker
loads the emitted native image and supplies immutable inputs; all field,
clock-policy, replay, payload, signature, and map-transition decisions execute
inside HIA machine code. Allocation uses the compiler's ordinary owned-buffer
runtime. The caller's third `mutbuf` argument is unused and remains unchanged.

## Complete method and real callback

The original source is `trillionnium/crates/trnm-types/src/relay.rs`. The separate
retired `relay/verifier.rs` source is not part of the compiled original module.
The implemented sequence is:

1. Invoke the complete native [field preflight](RELAY_AUTH_PREFLIGHT.md).
2. Compare the timestamp with the first explicit clock sample using the entire
   unsigned 128-bit range and the original inclusive skew bound.
3. Look up the complete chain/task/session/sender sequence key. Reject a
   regression before a gap; a new key must start at sequence 1.
4. Check the complete chain/task/session/sender/nonce key for replay.
5. Refuse when either original map contains at least 100,000 entries.
6. Hash the actual payload bytes with native SHA-256 and compare the canonical
   hash text.
7. Execute the concrete signature callback described below.
8. Consume the second explicit clock sample only after a successful signature.
   Reject backward time before checking the original freshness bound again.
9. Update both private maps only after all checks succeed.

The callback is one explicit classical instance of the original caller-owned
callback interface:

```text
envelope.from == lowercase_hex(configured_public_key)
    && verify_hex_strict(configured_public_key,
                         envelope.signing_message(), envelope.sig)
```

The HIA path reuses the exact native signing transcript, strict point and
scalar admission, weak-point rejection, SHA-512, scalar reduction, and joint
Ed25519 verification kernels. It consumes actual public-key and signature
bytes. The Rust reference calls the unchanged original
`trnm_crypto_primitives::verify_hex_strict`; signatures are generated with its
actual `sign_hex`. Neither path calls the original test-only `sign_for_test`
or accepts a signature-success boolean.

This callback profile does not establish a PQ trust root. Configuration and
clock samples are explicit private-fixture inputs. Their use tests the
original state machine under a specified configuration; it does not prove an
externally trusted key, current wall-clock time, clock-provider integrity, or
production ingress authority.

## Ownership and atomicity

The two map representations retain all key bytes by offset and length into the
same immutable, held history buffer. A sequence entry contains four complete
string spans and its sequence; a nonce entry contains five complete spans.
Lookup compares exact byte lengths and bytes, including interior NUL and
Unicode characters. No digest or truncated key stands in for equality.

The release entry allocates map storage itself, explicitly initializes both
counts to zero, and appends or updates records only after successful
verification. Every ordinary refusal leaves both maps unchanged. The maps are
not output, and their writable buffers are never supplied by the caller.

Each envelope is copied into an exact-length private owned buffer before its
typed frame is decoded. This preserves the field parser's exact extent while
the replay keys continue to refer to the immutable original history. All
temporary buffers and map owners are dropped on return. Allocation and outer
transport failures leave the complete public output unchanged; observations
are staged privately and published only after the complete finite history.

## Private input profile

All integer fields use little-endian encoding. The namespace is `RLVH0001`.
The outer input is at most 16 MiB and contains at most 4,096 envelopes. The
configured chain string is at most 4,096 UTF-8 bytes. These are explicit private
consumer bounds, not changes to the original wire protocol or replay limit.

| Offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | 8 | `RLVH0001` |
| 8 | 8 | Constructor: 0 strict, 1 for chain, 2 legacy compatible, 3 new |
| 16 | 16 | Original maximum skew, unsigned 128-bit |
| 32 | 32 | Configured classical Ed25519 public-key bytes |
| 64 | 8 | Configured chain byte length |
| 72 | 8 | Number of envelope records |
| 80 | 8 | Reserved, must be zero |
| 88 | variable | Configured UTF-8 chain, followed by records |

Each record is an envelope-frame length as LE64, a first clock sample as
LE128, a second clock sample as LE128, then the exact `RLPF0001` envelope frame
documented in [field preflight](RELAY_AUTH_PREFLIGHT.md). The frame's constructor
mode and expected-chain transport string must exactly match the fixed history
configuration. They cannot reconfigure a running history. Each envelope frame
is at most 3 MiB. The complete outer framing is admitted before any record runs.

The configured chain bound ensures every field-admitted, key-bound transcript
fits the existing 8,192-byte private transcript buffer. The original field
method still has no artificial 256-byte chain bound. Payloads remain subject
to the original 2 MiB bound. The selfhost test fixture explicitly permits larger
read-only loans; the direct foreign wrapper retains its 1 MiB input limit.

## Output observations

A successful outer invocation returns 0 and publishes `RLVO0001`, the LE64
record count, the final sequence-map count, and the final nonce-map count.
Each record then contributes eight LE64 words:

| Word | Meaning |
| --- | --- |
| 0 | Original method status, or explicit private typed-frame refusal |
| 1 | Actual signature-callback calls for this envelope, 0 or 1 |
| 2 | Actual post-signature clock-callback calls, 0 or 1 |
| 3 | Sequence-map count after the attempt |
| 4 | Nonce-map count after the attempt |
| 5 | Stored last sequence for this complete key, or zero when absent |
| 6 | Whether this complete nonce key exists after the attempt |
| 7 | Reserved zero |

Typed-field status codes retain the preflight mapping. Additional original
statuses are 30 `TimeSkew`, 31 `SeqRegression`, 32 `SeqGap`, 33 `Replay`,
34 `ReplayStateCapacityExceeded`, 35 `BadSig`, and 36 `TimeMovedBackwards`.
An outer zero is completion of the finite observation, not acceptance of every
record. Each record's own status determines its result.

Private statuses are 100 malformed framing, 101 namespace/configuration
inconsistency, 102 insufficient output capacity, 103 invalid UTF-8, 104 an
unexpected native primitive failure, 105 profile bound, and 106 allocation
failure. A private typed-frame refusal is an observation for that record and
does not update either map. The last-sequence and nonce-presence words are zero
when a complete typed frame is unavailable. No status is an exported authority
token or persistent replay checkpoint.

## Full original capacity boundary

The release entry's finite history starts empty and cannot accumulate 100,000
entries within its 4,096-record profile. The original 100,000 predicate is still
present in the shared transition. Its exact boundary is tested by the separate
[capacity fixture](../../platform/relay_auth_capacity/README.md), which builds
real full maps entirely inside native owned memory and then calls the same
transition. It never substitutes an externally declared count for records.

That test artifact is isolated from the release entry. Its constructor is not
included in the history image, and the history namespace has no restore or
prefill command. The test-only initialized records do not claim authenticated
history, durable recovery, or prior signature provenance.

## Original differential evidence

The [reference](../../tests/rust_relay_auth_history_reference.rs) includes the
complete unchanged original relay source, adds constructors and read-only
observations, and links the real locked `trnm-types` and crypto libraries.
The complete original method owns and mutates its actual `HashMap` and `HashSet`
through each history. Signature and clock call counts are observed by closures
that execute the real crypto operation and the explicit sample provider.
The only state-construction helper belongs to the separate full-capacity unit
fixture, mirroring the retained original capacity test.

The [native tests](../../tests/test_relay_auth_history.py) compare full per-record
observations on both machine emitters. They cover successful contiguous
sequences, duplicate nonces, independent complete key scopes, all constructors,
Unicode/NUL keys, real signature corruption, invalid public points, full u128
clock boundaries, failure rollback, payload limits, and exact 99,999/100,000
map boundaries. Original signatures, original state, and native state are all
computed; no expected acceptance or expected state is passed into native code.
