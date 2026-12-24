# Pinned CHB1 portable descriptor codec

The HIA entry `f0` accepts an independent expected SHA-512 pin followed by
one raw original CHB1 descriptor (maximum 2,048 bytes). It applies the
original domain `TRNM/Cell/HostSealedDualContext/v1\0` and original pin-before-
decode precedence. It requires canonical lengths, exact UTF-8 handling,
valid family syntax, required nonzero owner fields and generations, and two
distinct portable paths without empty, dot or double-dot segments. It
returns the byte-for-byte canonical accepted wire and leaves the output
untouched on rejection. The original borrowed runtime fields are not
transformed: worker runtime is its own SHA-256; the environment closure is
a separate model-context field. Neither path is opened by this component.

Return 0 indicates accepted canonical bytes. Codes 1 through 12 are the
original size, pin, magic, EOF, family-size, UTF-8, path-size, trailing-byte,
family syntax, owner identity, portable-path and distinct-path boundaries,
respectively. Codes 100 and 101 are private ABI capacity and hash-internal
failures. The SHA-512 scratch arena is 131,232 bytes; portable code uses only
the existing pinned core, byte operations and strict UTF-8 primitive.

One existing locked original test build runs the original CHB1 vector and
real CPV4+sealed scopes plus the codec status precedence oracle. The original
Rust implementation is not modified. Both pinned HIA test routes must
produce the exact canonical original bytes or exact original refusal and
unchanged output. This does not grant CPV4 authority, change generations,
transfer descriptors, switch production routing or qualify other hosts.
