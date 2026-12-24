# Private native full-content/PQ consumer

This executable composes the original
[`observe_bytes`](../../../trillionnium/crates/trnm-protocol/src/content_commitment.rs)
and
[`verify_candidate_content`](../../../trillionnium/crates/trnm-crypto-primitives/src/pq_content_auth.rs)
relations in one private native process. It reads the complete actual content,
constructs its CCH1 observation, binds the whole expected claim to the expected
CPQ1 envelope, and executes the existing complete native ML-DSA verifier. The
product has no Python, Rust, C library or dynamically loaded runtime.

The raw input contains profile binding values, pinned public keys, expected
claims, expected envelopes, signature wires and actual content. It has no
serialized verifier, observed-content object, checked flag, previously used
budget counters or successful signature observation. The native process creates
and retains these values privately, including both cumulative budgets, across
every attempt in a batch.

The profile and pins are explicit local inputs. This computation establishes
the mathematical content/signature relation under those inputs. It does not
identify an installed Node owner, authenticate who selected the pins, grant
live authorization, establish freshness or authorize an irreversible effect.

## Native execution and custody

[`controller.hepta`](controller.hepta) first checks the entire private transport
grammar, including all extents and trailing bytes. It then requests the actual
[`pq_profile_auth.hepta`](../../src/crypto/pq_profile_auth.hepta) constructor,
which binds the selected profile and validates and canonicalizes the complete
pinned key set. Invalid binding and constructor errors preserve their original
order. Both ML-DSA-65 and ML-DSA-87 use the existing native mathematical verifier.

For each attempt, the controller performs these operations in order:

1. Decode the expected CCH1 claim and the independently supplied observation
   context. Malformed claims do not consume a read or signature reservation.
2. Reserve one full read and `actual_content_length + 1` bytes, including the
   original EOF probe charge. A failed reservation becomes permanently
   exhausted and saturates both counters to their configured maxima.
3. Hash the exact original domain, complete 149-byte CCH1 header and every
   actual content byte with the shared native SHA-512 implementation. The
   declared length in the observation is the length of this complete extent.
4. Compare the expected claim's profile with the privately constructed verifier,
   generation with the expected owner generation, kind with its original
   purpose, and all 213 encoded claim bytes with the complete expected payload.
   Compare every byte of the expected and freshly observed claims.
5. If binding fails, invoke the real native signature-budget reservation before
   returning `Binding`. A budget error takes precedence. If binding succeeds,
   call the real native profile verifier with the complete wire and expected
   envelope; its cumulative budget, wire decoding, signer checks and signature
   checks execute normally.
6. Only a successful signature check publishes the original signed message,
   profile ID, signer count and complete observed claim. Failure records contain
   only error and budget observations; all success fields remain zero.

Purpose matching is unchanged: state snapshots use Recovery, migration
checkpoints use Migration, and release artifacts, model manifests and model
payloads use Release. A real signature of a digest alone, another purpose,
another generation, another profile or another content claim cannot bypass
these joins. Binding errors consume the same original reservation as other
failed signature attempts; reservations are never refunded.

The immutable input, profile owner and controller workspace occupy distinct
ranges of a fresh anonymous mapping. The profile entry receives only the first
131,360 bytes of scratch. It cannot see the later controller metadata, generated
request or publication area through that scratch argument. Signature requests
are constructed internally and copied from the complete raw input only after
their corresponding joins. Neither private budget state nor verifier state is
accepted from stdin.

The reviewed syscall adapter disables process dumpability, reads through EOF,
handles interrupted and short reads and writes, and accepts no command-line
arguments. It invokes exactly two fixed machine-code entry points: the HIA
controller and the unchanged HIA profile verifier. It writes no result until
the complete batch has finished. An invalid transport, unexpected internal
status or allocation/read failure cannot publish a preceding partial batch.
An output-device failure after writing starts can of course leave a partial
byte stream; this executable does not provide a durable transaction.

## Private PQCCH001 input

All private integer fields are little endian unless explicitly marked. The
fresh transport does not modify the original CCH1, CPQ1 or signed domains.

| Header offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | 8 | `PQCCH001` |
| 8 | 8 | Profile tag: 1 legacy ML-DSA-65, 2 candidate ML-DSA-65, 3 candidate ML-DSA-87 |
| 16 | 8 | Encoded pinned-key-list length |
| 24 | 8 | Attempt count, 0 through 128 |
| 32 | 8 | Maximum cumulative content reads |
| 40 | 8 | Maximum cumulative content bytes, including EOF probes |
| 48 | 128 | Existing native profile-binding descriptor |
| 176 | Variable | Existing native pinned-key-list encoding |

The binding descriptor is network, parameters and genesis (32 bytes each),
protocol version (LE32), scope (one byte), optional-retirement presence (one
byte), two reserved zero bytes, activation height (LE64), retirement height
(LE64, zero when absent), and eight reserved zero bytes. Scope is the original
1 through 4 enumeration. The key list is a LE64 count followed by each key's
LE64 length and complete bytes; its encoded extent is 8 through 65,536 bytes.
Shape checks do not replace the actual profile/key constructor.

Each attempt follows immediately after the preceding extent:

| Row offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | 8 | Expected-envelope extent length |
| 8 | 8 | Complete CPQ1 wire extent length |
| 16 | 8 | Complete actual-content extent length |
| 24 | 141 | Observation context: CCH1 prefix through generation |
| 165 | 213 | Complete expected CCH1 claim |
| 378 | Variable | Expected envelope, then CPQ1 wire, then actual content |

The observation context consists of `CCH1`, a 64-byte profile ID, one content
kind byte, a 64-byte instance and a BE64 generation. Its profile and instance
must be nonzero. The expected claim adds BE64 content length and a 64-byte digest.
The expected-envelope descriptor is the existing native representation:
LE16 purpose, six zero bytes, seven LE64 fields (generation, epoch, sequence,
valid-from, valid-until, signer count and payload length), then the complete
64-byte signer IDs and payload.

The exact private bound is 2,097,152 input bytes. Expected envelopes occupy
64 through 131,072 bytes; wires may occupy 0 through 131,073 bytes. The last
value is deliberately one byte above the original wire limit, so the real
budget failure is observable. A maximum of 128 attempts and the whole-input
bound apply together. These are explicit local executable limits, not a
widening or completeness claim for an unbounded streaming API.

## PCRES001 output

The output begins with `PCRES001`, followed by LE64 record count, global error
class and global detail. A profile/read-budget constructor error returns this
32-byte header with zero records. Otherwise, exactly one 1,536-byte record is
returned for each attempted row, including refusals.

| Record offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | 8 | Result class |
| 8 | 8 | Original mapped detail |
| 16 | 8 | Cumulative read reservations |
| 24 | 8 | Cumulative reserved content bytes |
| 32 | 8 | Sticky content-budget exhaustion |
| 40 | 8 | Cumulative signature verifications reserved |
| 48 | 8 | Cumulative signature wire bytes reserved |
| 56 | 8 | Sticky signature-budget exhaustion |
| 64 | 8 | Complete original signed-message length, success only |
| 72 | 8 | Actual signer count, success only |
| 80 | 64 | Actual constructed profile ID, success only |
| 144 | 213 | Complete freshly observed claim, success only |
| 357 | Variable | Complete original signed message, success only |
| After message | Remainder | Zero padding through byte 1,535 |

Classes are 0 success, 1 content/envelope `Binding`, 2 original profile-policy
error, 3 original signature error, 4 content-read error, 5 expected-claim decode
error and 6 observation-context decode error. Policy and signature details
retain the mappings of the shared native profile verifier. Content details are
1 `CandidateOnly`, 2 `InvalidContext`, 3 `Encoding`, 4 `Budget`, 5 `Truncated`,
6 `TrailingBytes` and 7 `Mismatch`; the actual complete-byte observation uses
only the applicable subset. The exact decoded extents and final stdin EOF
provide the byte-reader boundary. Generic `Read` I/O fault injection and
truncated/trailing underlying readers are outside this byte-only adapter.

Exit 64 means an invalid local transport or command-line argument and publishes
no output. Exit 70 means an internal native invariant failure; exit 71 means a
syscall failure. A completed batch exits zero even if its records describe
semantic refusals. The record result, not the process exit alone, determines
whether the mathematical relation succeeded.

## Build and source binding

[`build.py`](build.py) requires the pinned self-hosted compiler and its exact
qualified SHA-256. It compiles the canonical controller and canonical profile
entry to objects with one `f0` export, no imports and no relocations, extracts
their exact machine code, and invokes the native
[`emitter.hepta`](emitter.hepta) to construct a static Linux x86-64 executable.
The emitter performs all geometry/capacity checks before writing; negative
controls verify unchanged refusal buffers. The static executable has an RX
load segment, a non-executable stack and no dynamic loader.

The receipt binds all three compiler receipts, every included HIA source and
the component manifest, the directly imported build helpers, compiler lock and
compiler-binding record, and the exact inspection tools. Source/tool hashes
are rechecked after construction. The builder checks byte-for-byte code
preservation, the normalized reviewed adapter hash and both fixed call targets.
There is no interpreter, alternative compiler or hosted verifier fallback.

```sh
python3 -B -m hia.platform.pq_content_checked.build --output /tmp/pq-content-build
python3 -B -m unittest -v hia.tests.test_pq_content_checked
```

## Complete original differential

The [test](../../tests/test_pq_content_checked.py) builds the complete unchanged
`trnm-crypto-primitives` crate and its locked Cargo graph with the repository's
pinned Rust compiler. Its
[reference adapter](../../tests/rust_pq_content_checked_reference.rs) calls the
actual original profile binder, `CandidateProfileVerifier::from_pinned_keys`,
`ContentClaimV1::decode`, `observe_bytes` and `verify_candidate_content`. It
reads the original public getters for the resulting full message, claim,
profile, signer count and budget counts. No source overlay, copied signature
verifier, copied binding predicate or copied content hash provides the oracle.

The original signature budget exposes counts but no exhaustion getter. The
reference therefore records whether an actual original `ProfileError::Budget`
has occurred; it does not copy the private reservation logic or invent a flag
getter. Later attempts independently check the original sticky behavior.
Content-budget exhaustion uses its actual public getter.

Fixtures use actual deterministic test keys and original Rust signing methods
for both algorithms, all five content kinds and one, two and eight signers.
They also produce mathematically genuine signatures of deliberately wrong
generation, purpose, profile, kind and digest-only payloads. These distinguish
full content binding failures from signature corruption. Other controls mutate
every claim/context byte, corrupt signatures and wire fields, exercise both
cumulative budgets and their error order, vary pinned keys and constructors,
mutate raw records, truncate the transport, test exact whole-input limits and
deliver stdin through fragmented pipe writes. Every differential compares the
entire returned byte stream, including zeroed success fields and all counters.

This closes a private native caller gap for complete content/signature checking.
Selection of live owners, immutable content custody, freshness, irreversible
consumption, recovery, persistent-node integration and production activation
remain separate. The original packages and tests remain retained; this
executable grants no package retirement or whole-project completion status.
