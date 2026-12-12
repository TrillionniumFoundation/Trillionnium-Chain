# Single-entry raw Release Finality V2 verification

`release_finality_bundle_wire.hepta` accepts the three original JSON documents
as immutable bytes: the independently pinned committee, independently pinned
trusted context, and untrusted certificate bundle. One native HIA invocation
parses those bytes, derives all three identities, and verifies both certificates
before publishing the complete result. The host transport supplies only lengths
and the unchanged documents. It supplies no acceptance decision, normalized
JSON, replacement identity, expected signer count, or cryptographic result.

The retained [Rust reader](../../../trillionnium/crates/trnm-pon-node/src/release_finality.rs)
is the independent comparison implementation. This entry preserves its accepted
canonical Release Finality V2 grammar and successful 120-byte projection.
Malformed raw input has a local refusal status; it does not promise the Rust
reader's distinctions between canonical, shape, digest, numeric, and size errors.

## Native composition

All parsing and cryptography reuse the original admitted HIA source functions.
The component manifest names the complete closure explicitly, and each source
is independently admitted before its selected functions enter this component.

| Native function | Responsibility |
| --- | --- |
| `rfw_parse_span` | Isolate the exact committee document, call `rcr_parse`, and convert its typed result to the committee verifier frame |
| `rfsj_project_subject` | Admit canonical trusted/presented contexts and the statement |
| `rfbe_extract` | Extract the four exact object spans from the complete bundle |
| `rcj_parse` | Admit each complete certificate, preserving its actual enclosing and nested phases, bodies, signer keys, and signatures |
| `rfu_verify` | Admit the committee keys and quorum, derive committee/context/statement identities, compare the trusted context, and verify availability followed by commit |

The bundle span scanner alone grants no JSON acceptance. Every returned object
is copied into an exact private owner and passed in full to its canonical leaf.
The committee and subject parsers likewise see only their declared document or
span. Truncating a document cannot borrow a missing byte from its neighbor.

The raw parser creates the existing [typed bundle frame](RELEASE_FINALITY_BUNDLE.md)
in private memory and then copies its exact used extent into another immutable
owner. `rfu_verify` performs all identity derivation and signature verification
against that same immutable request. The typed stage never becomes a successful
public result. Enclosing and nested phase values are retained; the internal
expected-role bit cannot replace the phase that was actually signed.

The certificate leaf uses one `rcj_literal` selector for its 13 literal bodies.
Its original helper names remain thin wrappers, and its original `f0` and
`rcj_project_phase` entry points remain available. The subject leaf similarly
retains `rfsj_hash` as a 32-byte wrapper around the shared bounded `rfsj_hex`;
`rcj_signature` calls that helper for 64 bytes. This source reuse keeps the
complete component inside the unchanged 128-function and 8,192-instruction
compiler limits. No grammar or cryptographic algorithm is copied into the
orchestrator.

## Local transport

`f0(readbuf input, mutbuf output, mutbuf scratch) -> u32` consumes this private
envelope. Word fields are little-endian u64. This envelope is a local API frame;
it changes no protocol domain or stored schema.

| Offset | Bytes | Field |
| --- | ---: | --- |
| 0 | 8 | ASCII `RLFW0001` |
| 8 | 8 | Committee document byte length `m` |
| 16 | 8 | Trusted context document byte length `c` |
| 24 | 8 | Certificate bundle document byte length `b` |
| 32 | `m` | Unchanged raw committee JSON |
| `32+m` | `c` | Unchanged raw trusted context JSON |
| `32+m+c` | `b` | Unchanged raw bundle JSON |

Every document must contain 1 through 2,097,152 bytes, preserving the original
per-document input limit. The whole input must contain exactly `32+m+c+b`
bytes, at most 6,291,488. Integer overflow, extra bytes, empty documents, wrong
magic, and inconsistent boundaries are refused before any semantic result.

Successful documents use exact fields, canonical sorted ASCII JSON, unsigned
integers at most `2^63-1`, lowercase fixed-width hexadecimal, and at most 32
members and votes per phase. The complete valid grammar fits the existing
leaf limits: the largest canonical context is 409 bytes, statement 518 bytes,
and bundle 28,278 bytes. The bundle scanner's 32,768-byte ceiling therefore
does not exclude an otherwise accepted original bundle. Larger documents still
receive a refusal; the 2 MiB original limit is never raised.

## Publication and resource boundaries

The output requires 120 bytes and scratch requires 140,800 bytes. Success writes
exactly the same result as the typed entry:

| Offset | Bytes | Result |
| --- | ---: | --- |
| 0 | 32 | Native committee identity |
| 32 | 32 | Native context identity |
| 64 | 32 | Native statement identity |
| 96 | 8 | Commit view |
| 104 | 8 | Availability signer count |
| 112 | 8 | Commit signer count |

All refusal paths leave the entire external output unchanged, including a late
invalid commit signature. The successful output suffix and the scratch suffix
after byte 140,800 remain unchanged. Raw spans, projected subjects and phases,
the staging frame, and the exact typed request have explicit private owners;
every allocation failure releases already-created owners. Scratch may change
while parsing or verifying a request that is ultimately refused.

| Status | Meaning |
| ---: | --- |
| 0 | Complete raw bundle verified |
| 1 | Local envelope, canonical leaf, object span, or typed-frame refusal |
| 2 | Insufficient external output |
| 3 | Insufficient scratch |
| 4 | Private allocation refused |
| 5 | Internal cryptographic component contract refused |
| 16–22 | Integer, Committee, Context, Statement, Certificate, Vote, or Signature semantic refusal from the typed verifier |

Local parsing completes before the typed semantic sequence. Consequently raw
error classification can differ from the Rust reader even though both reject
the request. Tests record the actual original and native statuses separately
and require exact agreement on acceptance and the entire successful result.

## Qualification and remaining boundary

The dedicated Rust adapter is appended to the unchanged retained reader with
its exact locked dependencies. It decodes only the transport lengths and passes
the original three slices directly to `verify_certificate`. Python may generate
test JSON and request fresh signatures from the retained Rust implementation;
it does not construct the native typed request or decide signature acceptance.

The native tests cover retained raw fixtures, fresh maximum-member signatures,
exact quorum and single-member cases, maximum integers and optional next
committee, phase/body/identity splices, every byte of an actual signature,
malformed canonical encodings, wrong owner boundaries, output atomicity, exact
capacities, and the original 2 MiB document limits. A separate native fixture
exercises the shared 32/64-byte hex helper with invalid counts and arithmetic,
read, write, and quote boundaries. Existing subject, certificate JSON, span
pipeline, binding, and typed bundle tests cover compatibility of reused leaves.

Both pinned backends execute the normal raw corpus and local capacity controls.
The large-document controls use the selfhost private-input profile and actual
buffers up to 6,291,488 bytes. The direct test harness has a 1 MiB input ceiling;
large-document coverage is not attributed to that harness or simulated with
forged buffer lengths.

```bash
python3 -B -m unittest -v hia.tests.test_release_finality_bundle_wire
```

Committee and context provenance remain the caller's obligation: placing bytes
in the same envelope does not establish an independent trust source. This local
reader does not integrate a live Node, control vote or lock ownership, perform
storage or installation, attest model quality or retention, or authorize
production activation. Those whole-chain obligations remain separate gates.
