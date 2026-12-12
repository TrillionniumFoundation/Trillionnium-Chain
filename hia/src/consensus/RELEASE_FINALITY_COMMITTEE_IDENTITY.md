# Typed Release Finality V2 committee identity

The native kernel derives the original SHA-256 identity over
`TRNM-RELEASE-FINALITY-V2\0` and canonical sorted committee JSON. It checks
the original u63 numeric bounds, quorum intersection and attainability,
and strict lexicographic ordering of 1–32 fixed-width member keys. Members
must already be admitted as canonical, non-weak Ed25519 points by the owner;
the kernel does not perform that admission, parse raw JSON, authenticate
roster provenance, verify a certificate, or authorize activation.

The private input starts with ASCII `RLFI0001`, then epoch, fault bound and
quorum (three u64 LE words), a 32-byte genesis ID and an exact sequence of
32-byte keys. The kernel derives the roster size from the frame extent.
It needs 4096 scratch bytes; the suffix remains untouched. Status 0 writes
the 32-byte digest, leaving the output suffix alone. Refusals leave both
buffers unchanged: 1 malformed local frame, 2 capacity, 16 original
Integer, 17 original Committee.

Tests call the actual retained Rust verifier with typed reconstructed
canonical committee bytes and an empty context, which stops the original
immediately after committee admission. The original unchanged identity
function then yields the expected digest. Both pinned backends run the
retained fixture, valid generated keys, numeric boundaries, and ABI controls.
