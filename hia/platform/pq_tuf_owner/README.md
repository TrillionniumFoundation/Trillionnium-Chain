# Same-process native TUF signing and verified Value ownership

This component provides the original seed-backed TUF ML-DSA-65 signing and
verification boundary through an ordinary Linux x86-64 C ABI. The public header
is [pq_tuf_owner.h](pq_tuf_owner.h). The library retains the existing 55 PQ
interfaces and adds 16 TUF interfaces.

The actual TUF canonicalization, SHA-512, ML-DSA signing, signing self-verification
and verification run in HIA-generated machine code. The ownership layer is also
emitted by native HIA. Its normal shared library uses the system dynamic loader
and libc allocation, copying and release functions. It is a different delivery
surface from the syscall-only [TUF message executable](../pq_tuf/README.md);
it does not claim that libc or the dynamic loader is absent.

## Public operations and ownership

| Operation | Result and lifetime |
| --- | --- |
| value_from_jvt1 | Validates a typed JVT1 input and returns an independent, immutable normalized Value. |
| sign_v1 | Borrows a live PQ signing key and Value; returns an owned signature or TUF error. The existing native sign-and-self-verify operation is called. |
| verify_borrowed_v1 | Borrows a pinned PQ verifier and Value. Successful observation refers to that exact Value, which must remain live and immutable. |
| verify_owned_v1 | Clones the Value into private native storage, verifies that clone, and returns an observation owning it. |
| observation_signed_value | Returns a borrowed, immutable Value pointer from a successful observation. Never drop that pointer separately. |
| observation_signer_key_id | Returns the actual verified PQ signer's 32-byte identity, held by the observation. |
| signature_bytes | Borrows the 3,309-byte signature from its owner. |
| error_display | Borrows an error and returns an independent UTF-8 text owner. Repeated formatting does not consume the error. |
| drop | Releases one exclusively owned handle. Null is accepted. A borrowed observation does not release the original Value. |

All function names have the trnm_tuf_ prefix. Every result-returning function uses
the two-register trnm_tuf_result defined in the header. Views use the existing
trnm_pq_view representation. No public operation accepts a canonical digest,
domain prefix, caller-asserted signer identity, or authenticated observation.
Only actual successful PQ verification reaches observation allocation.

Borrowed observations preserve the original Rust public API's Value identity.
The owned operation is an explicit C-platform extension: it holds an independent
clone that survives destruction of the original Value, signature, signing key
and verifier. The comparison caller also invokes the original public verifier on
an independent Rust Value clone; it does not claim that Rust exposes an owned
TUF observation API.

Handles must be live allocations from this library. Inputs must be readable for
the complete call, and lengths must describe their real extents. Exclusive
release and immutable shared access are ordinary C memory obligations. The
header's kind checks do not turn arbitrary foreign pointers, stale handles or
caller-mutated owner storage into safe inputs.

## Typed Value semantics

JVT1 represents a parsed serde_json::Value, rather than raw JSON text. The
constructor validates the complete typed transport, including UTF-8 and finite
floating-point payloads, before publishing an owner. Its native normalization
sorts object keys, keeps the last value assigned to a repeated key, and represents
nonnegative i64 numbers as u64, matching the original logical Value. Nested
arrays and objects retain their normalized values.

This constructor is not a JSON parser. The original TUF boundary requires its
caller to reject duplicate fields when parsing trusted JSON metadata. Typed
JVT1 duplicate-key fixtures check logical map construction and normalization;
they do not waive that caller requirement.

Construction does not impose TUF's business limits. A Value can contain a float,
a non-object root, or more data than the TUF profile accepts. The actual TUF
operation decides the business error in the original order. Private request,
normalization and canonicalization storage is allocated from the complete typed
input size. There is no new one-mebibyte transport or mutable-buffer limit.

The new normalization traversal uses six small functions plus 16 byte-identical
helpers from the reviewed presign source. An initial single-function version
passed Core admission but the actual pinned compiler refused its 20-argument
branch. The retained compiler diagnostic identifies error 15 at the original
16-argument guard. Factoring the traversal resolved that admission failure
without changing the compiler, Value limits or semantic behavior. The failed
compiler request, output and diagnostic are retained separately.

## Error ordering and limits

For valid live C handles and representable Value inputs, the native boundary
preserves Scheme, object-root, traversal Integer/Limit, then Crypto precedence.
It uses exactly the scheme ml-dsa-65/1, the original OLPC canonical bytes, SHA-512,
and the 68-byte message consisting of tuf byte 01 followed by the digest. The PQ
operation uses pure ML-DSA-65 with an empty context.

| Business code | Original variant |
| --- | --- |
| 1 | Scheme |
| 2 | MetadataObject |
| 3 | Integer |
| 4 | Limit |
| 5 | Crypto, owning the actual native PQ error |

Crypto error accessors preserve the PQ code and both detail fields. Display text
is byte-for-byte compared with the original public error formatter. A successful
C result can contain an error owner of kind 255; callers must check its kind.

The original canonical-size limit is 1,048,576 bytes, the value-count limit is
65,536, and the maximum depth is 64. The underlying PQ exact-message budget
remains 65,536 bytes; this adapter supplies exactly 68. Signature encoding remains
3,309 bytes. Scheme errors can precede a bad root or signature, and traversal
order determines whether an early Integer or Limit error wins.

ABI statuses are separate from the business enum: 103 allocation failure,
104 invalid C argument or typed transport, and 105 an internal refusal. A
nonzero ABI status has no result handle. As in the existing public PQ C owner,
platform allocation can precede a business check. Allocation-failure equivalence
with Rust, which can abort on allocation failure, is not claimed.

Every invocation owns its mutable request and work buffers. No shared mutable
canonicalization cache is used. Ordinary drop wipes the new owned heap extent
before freeing it, and the private 68-byte message is cleared before return.
This is not a whole-register/stack erasure or constant-time qualification.

## Source and image binding

[build.py](build.py) first binds four actual objects from the unchanged PQ builder:
auth-private.o, verify-private.o, profile-private.o and owned.o. It requires the
complete eight-stage roster, thirteen successful native invocations, fixed compiler
identity, and request/output identities for all four units. Missing, failed,
timed-out or substituted compiler stages are rejected.

The default qualification invokes that unchanged PQ builder afresh. The TUF
build compiles the exact presign source to a private object, compiles the new
Value normalization source, and executes the actual native ownership emitter.
The emitted relocation object must equal the independent GNU assembler reference
from [owner_linux_x64.S](owner_linux_x64.S) byte for byte. The assembler is a
reference check, not the delivered object's producer.

The new linked image contains the unchanged PQ objects, both private HIA bodies
and the emitted owner object. Private symbols are hidden, exactly 71 public
exports are required, and calls to defined functions bind within the same image.
There is no application callback or host-language business proxy. The build
retains source inputs, actual compiler requests and stdout objects, reference
assembly, disassembly, relocations, linking and dynamic-dependency observations.

## Qualification and retained evidence

The dedicated wrapper is
[test_pq_tuf_owner.py](../../tests/test_pq_tuf_owner.py). A fresh run retains:

- The complete original crypto gate: 343 tests, two doctests, strict Clippy,
  formatting, the actual locked graph and retained test executables.
- The complete original TUF source and its retained public tests, followed by a
  freshly compiled public-method caller linked to that source-bound all-feature
  library graph.
- 206 original/native Value and signing comparisons, including 139 real
  signatures compared byte for byte.
- 294 borrowed and 294 independent-clone verification results, with malformed
  signatures, wrong keys, wrong Values and non-TUF signed messages.
- All canonical-size, value-count, depth, UTF-8, integer, duplicate-map and error
  ordering fixtures in the retained typed TUF corpus.
- 31 normal control groups, including malformed typed inputs, live-kind
  refusals, eight threads making 32 calls over immutable shared inputs, eight
  independent observations surviving release of all inputs, a compiled C caller
  and C++ header admission.
- Ten ordinary native-emitter controls and sixteen source/evidence substitution
  controls. These do not inject process or kernel faults.
- Complete source-before/source-after identities and a reader that checks the
  actual retained native image, objects, original executable and observations.

The observed complete public-method JSONL files in the first development run
were byte-identical, including normalized Values, signature bytes, signer
identities, error text and both forms of verification. Development results are
not a substitute for the current source qualification.

Set HIA_PQ_TUF_RUST_BIN and HIA_PQ_TUF_PROVIDER_ENV to the same explicit original
Rust and pinned provider environment used by the TUF message gate. Native
toolchain variables remain HIA_TOOLCHAIN_ROOT, HIA_NATIVE_COMPILER and
HIA_NATIVE_COMPILER_SHA256. Use a fresh absolute HIA_PQ_TUF_OWNER_EVIDENCE
directory; the wrapper retains it on both success and failure.

A direct invocation is:

~~~sh
python3 -I -S -B hia/platform/pq_tuf_owner/qualify.py \
  --output /absolute/fresh/tuf-owner-qualification \
  --rust-bin "$HIA_PQ_TUF_RUST_BIN" \
  --provider-environment "$HIA_PQ_TUF_PROVIDER_ENV"
~~~

Optional --original-base and --full-original-base parameters, also exposed as
HIA_PQ_TUF_OWNER_ORIGINAL_BASE and HIA_PQ_TUF_OWNER_FULL_ORIGINAL for the wrapper,
reuse only independently checked complete original dependency evidence. The
full original reader validates the retained binaries, every stage, actual
compiler graph, source and logs; that evidence is retained with the new result.
The public caller is always compiled and executed anew, and the actual PQ and
TUF native objects are always rebuilt. Reports explicitly identify dependency
reuse. The 240-second native public-family execution budget is preserved.

## Remaining boundary

This closes the normal seed-backed TUF signing/self-verification, borrowed
observation and independent owned-observation C ABI boundary. It does not
implement an OpenSSL-owned signing-key constructor, a TUF client, threshold role
policy, root rotation, freshness or activation. Whole-crypto retirement, live
Node integration, constant-time qualification, complete allocation/fault-path
equivalence and whole-process secret erasure remain open. A signature observation
carries no release, FinalUse or other application authority.
