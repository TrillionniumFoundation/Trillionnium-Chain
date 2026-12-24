# SHA-256 batched update public research v1

This is an evidence-only source candidate, not active HIA source or a production
runtime profile. The source patch modifies the two accepted update loops only.
The original SHA-256 compression, initialization, finalization, standalone feed,
all declared length and state guards, and original raw release wrapper are
unchanged. Old input/output/complete state bytes agree with the candidate on
both independently emitted Direct and Selfhost machine backends. The exact
original source and component manifest identities, source patch, both test
entry templates, original locked Rust SHA2 reference, all machine receipts and
measured per-run results are retained here.

The native benchmark hashes public synthetic 4,390,912 bytes in 67 updates
of 65,536 bytes, verifying exact digest and complete final scratch. Original
native and candidate costs are paired on one CPU with alternating order.
The Rust SHA2 release target is actual locked 0.10.9, opt-level 3; its internal
CPU interval excludes subprocess startup. Native intervals include the 69
actual FFI calls and minimal Python loop/check overhead. These are local
public hash costs, not a network/deadline or service-budget qualification.
The separate compression-only probe has no digest/owner authority: it compares
exact chaining/schedule/block bytes before padding and quantifies the remaining
original compressor + bulk copy cost. It intentionally omits owner counters,
finalization and output, not a substitute for the digest tests.

Reproduction: retain original `hia/src/crypto/sha256_stream.hepta` and exact
`hia/components.json` plus every declared HIA dependency. In a separate
candidate copy apply `source-candidate.patch` (never to an unqualified
operational tree). Build the original `hia/src/release_bundle/raw_artifact_sha256.hepta`
and standalone SHA stream via the pinned `hia/tools/toolchain.py:build_native`,
`byte_exports=("f0",), kind="shared"`, both backends, using the pinned E3 compiler
hash for Selfhost. Store as original/batched `raw-{backend}.so` and
`standalone-{backend}.so` and matching receipt JSONs. For test-only boundary and
compression probes concatenate their exact entry template with all source bytes
beginning at the original `fn tr_sha_init(` declaration, respectively, keeping
the original source untouched. Compile boundary for both source versions and
compression-only for the original; no active manifest entry is introduced.
Use the actual locked release target SHA2 0.10.9 Cargo artifact (not the host
build-dependency artifact) with Rust 1.95.0 and the provided reference source.
Place executable and test scripts alongside the two artifact directories;
run `python3 -u sha256_batched_differential.py` then
`python3 -u measure_sha256_compression.py` in the separate research directory.

The batched update improves both native backends materially, while no
production security, service-time, broad HIA migration or cryptographic
authority closure is claimed. The remaining compressor is still far slower
than the optimized original Rust SHA2. The separate versioned word-primitive
proposal follows the actual pinned opcode inventory and original guarded
comparison; it is not implemented or qualified.
