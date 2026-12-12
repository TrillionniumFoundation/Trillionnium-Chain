# Native TUF presigning message

This component reconstructs the exact message consumed by the original narrow
[TAP 21 adapter](../../../trillionnium/crates/trnm-crypto-primitives/src/pq_auth/tuf.rs).
It accepts a typed parsed Value and the trusted scheme, performs original OLPC
canonicalization in HIA, streams the bytes through native SHA-512, and returns
the original 68-byte message. A persistent ordinary Linux x86-64 process owns
its request and working allocations. It releases both mappings before publishing
each response.

This is a message-construction boundary. It does not yet call the signing or
verification owner, construct VerifiedTufMetadata, implement a TUF client,
assign roles, check freshness, rotate roots, or activate a release. The existing
[PQ authentication owner](../pq_auth/README.md) remains the separate signing and
verification surface. A message alone grants no authentication or release authority.

## Original behavior

The scheme must be exactly ml-dsa-65/1, and the signed Value must be an object.
The complete canonical representation accepts only original i64 and u64
integers. A reached floating-point Value returns the original Integer error.
Keys are sorted by their original UTF-8 order. Strings retain their original
UTF-8 and control bytes and escape only quote and backslash.

The original limits remain 1,048,576 canonical bytes, depth 64 with the root at
depth zero, and 65,536 Values including the root but excluding object keys.
Error order is preserved: scheme precedes object and canonicalization checks;
a Value count and depth check precedes its body; a container checks its
immediate child count before opening bytes; an object's key and colon precede
its child's depth check. The message is the original four-byte TUF domain
followed by the 64-byte SHA-512 digest. No supplied digest or replacement
canonical byte string is accepted.

The private JVT1 representation is a parsed-Value transport, not a JSON parser.
Its typed duplicate object entries normalize to the same last-value map
observed by the original comparison. Callers of the original public TUF adapter
still have the original obligation to reject duplicate fields when parsing JSON.

## Native construction and ownership

[The Core source](presign.hepta) contains nine new functions and 29 exact
dependency functions from the existing Value, UTF-8 and SHA-512 implementations.
[The authoring check](authoring/generate.py) regenerates the Core graph and
requires those dependency declarations to remain byte-identical.

[The syscall reference](adapter_linux_x64.S) is independently assembled only
for inspection. The actual product is created by executing the compiled
[HIA emitter](emitter.hepta). [The builder](build.py) compares the entire emitted
image against that independent reference and the actual compiled Core text.
There is no hosted product-build fallback.

The ordinary image is 187,998 bytes. It has one RX load mapping and a
non-executable RW stack, with no dynamic loader. Its runtime contains no Rust,
Python or libc. Each request receives private RW input and work mappings.
The working extent is calculated from the actual input extent, never a
claimed child count. The original one-mebibyte limit applies to canonical
bytes; no extra one-mebibyte input-frame limit is introduced.

The private flat function uses disjoint live caller spans. A nonzero return
leaves output bytes unchanged; work may change. Its mutable working span is
larger than the public borrowed test wrapper for large Values. Qualification
does not increase that wrapper's existing one-mebibyte extent: the ordinary
native owner performs the allocations itself.

The exact request, response, exit and private buffer contracts are in
[abi.json](abi.json). EOF succeeds only between packets. A partial header or
body is an error. Earlier complete responses remain published when a later
packet or delivery fails; a partial final response is not a result.

## Reproducible qualification

Use the repository's pinned clean HIA compiler, Rust 1.95.0 and the environment
produced by the existing OpenSSL 3.5.9 provider preparation. Set
PYTHONDONTWRITEBYTECODE=1 and LC_ALL=C. The output directory must be fresh and
outside the source tree.

Run the qualification as a Python module from the repository root:

    python3 -B -m hia.platform.pq_tuf.qualify \
      --output /tmp/tuf-message-qualification \
      --rust-bin /path/to/rust-1.95.0/bin \
      --provider-environment /path/to/provider.env

The driver executes the unchanged full crypto prerequisite: 343 retained tests,
two doctests, formatting, strict Clippy and the actual locked all-feature Cargo
graph. An explicitly provided prepared prerequisite is accepted only after the
unchanged independent ML-DSA reader verifies all 79 commands and streams, all
34 retained executables and the exact current original source graph. The driver
copies every required retained artifact and validates it again; the report
explicitly distinguishes reuse from a fresh test execution. CI reuses its
already executed, same-source ML-DSA prerequisite and keeps the existing job
and execution limits. It then copies the complete original source closure and appends only a
private test observer to the original TUF module. A fresh original library and
the eight retained TUF integration tests execute without filters. The original
observer, not Python, determines every semantic result and message.

The 206 comparisons include integer extremes, floating-point rejection,
Unicode and every control character, duplicate typed maps, exact byte/depth/
Value limits, large-key and container error precedence, and irregular trees.
Three original public signing and verification crosschecks also preserve the
original borrowed Value identity and reject a changed domain.

The actual ordinary ELF handles all 206 requests in one process. Nine actual
HIA emitter rejection controls require atomic output preservation. Thirty-two
ordinary protocol and operating-system controls include truncated frames,
semantic refusal followed by success, malformed typed inputs, prior-response
preservation, real closed input/output descriptors and real address-space
allocation refusals. Eight same-process response observations check that raw
and working mappings are gone, descriptor ownership is unchanged, and no
host-language or libc mapping exists. The first header is delivered one byte
at a time. These controls do not claim EINTR fault-injection qualification.

The source and compiler are fenced before and after the run. Original sources,
actual commands, complete streams, original executables, the native emitter,
the compiled Core text and the final image are retained. Failure, timeout or
missing output remains failure. The full TUF signing/verification owner,
whole-crypto retirement, cross-target support and whole-chain completion stay
open.
