# Conservative Release Finality V2 semantic refusal witness

This native controller recognizes a narrow subset of the public Node Rust
`Committee`, `Context` and `Statement` error variants. Its precondition is a
successful native raw-load witness for the exact same immutable RLFR0001
frame. It does not accept a host verdict, raw intermediate projection or
trusted attestation. Passing the preceding load call is a caller protocol:
this artifact alone does **not** enforce that protocol or reproduce
canonical error precedence. Never interpret it on unproven bytes.

The controller reuses the unchanged raw preparation leaves. It first
projects the complete raw committee then runs actual strict key and quorum
admission. Only typed Committee refusal is recognized. It then projects the
trusted context, extracts raw bundle spans, and projects the presented
context and statement. Only the exact native context binding mismatch or
statement context-ID mismatch is recognized, after successful projections.
The order is intentional; for example, a wrong committee takes precedence
over both a stale context and a wrong statement binding. Where a later
projection is outside the supported grammar, the controller may decline to
classify an earlier semantic failure. It never converts a projection refusal
or allocation failure into a public Rust error.

The fixed private ABI is `f0(readbuf, mutbuf, mutbuf) -> u32`, with the
unchanged RLFR0001 pack, a destination that is never written, and 140,800
scratch bytes. Status 10 is Committee, 11 Context, 12 Statement, 3 Unknown.
Status 0 means the recognized semantic prefix passed, not that the
certificate passed. Certificate and vote verification, activation and trust
are outside the scope. Scratch suffix and all input/output bytes are kept.

The differential runs both actual pinned backends and the existing read-only
Rust public API built with locked dependencies. It includes competing errors,
independent pins, weak and reversed keys, an unsupported Shape/Digest/Integer
classification, and an invalid commit signature whose semantic prefix still
passes. There is no live Node hook or complete public error taxonomy claim.
