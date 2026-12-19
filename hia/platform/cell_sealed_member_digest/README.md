# Bounded digest computation in the original sealed loader

The private input is the declared u64 little-endian byte extent and
exact bytes from the already held Linux descriptor. Accepted extent
is 1–65,536 bytes. The native result is raw SHA-256 followed by the
original SHA-512 of `TRNM/Cell/PayloadContent/v2\0`, the u64 big-endian
extent and the same bytes. It binds exactly the existing SHA-256 and
SHA-512 helper functions without duplicating their compression routines.
It reuses a private arena sequentially, reserving the prior SHA-256
digest beyond the SHA-512 workspace, and publishes only after both unary
computations return. The output suffix does not change. Capacity and
frame refusal do not publish or write workspace.

A temporary exact original Rust fixture selects the native engine only
in the old verifier's existing fixed one-block positional read, after
its original kernel mode/seal/extent checks. The native engine supplies
both digests and the original payload SHA-256 comparison still runs
before using the SHA-512 observation, under the same original deadline,
cancellation and bundle lifetime. The original never reopens the file
or accumulates input blocks. Test delegation rejects larger or partial
original extents; larger original streaming and production are unchanged.
The bounded test carrier binds the exact compiled native image. The
independent original verifier body remains byte-for-byte intact; only
the temporary test caller chooses the derived sibling that substitutes
the digest calculation. The delegate does not also hash bytes in Rust.

Both stock compilers twice run the same locked original binary: the
unchanged positive fixture verifies all original sealed members and
the real pre-seal single-byte change exercises the exact original
digest refusal, no partial bundle and descriptor cleanup. Independent
raw algorithm comparisons exercise length, block and padding edges
and rejection, through the same existing mandatory one-build fixture.
No new authority, protocol or deployed syscall route is introduced.
