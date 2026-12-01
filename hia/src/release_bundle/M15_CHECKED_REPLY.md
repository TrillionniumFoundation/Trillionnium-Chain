# Private M15 post-verifier reply predicates

This deterministic finite profile implements the value predicates between
the original M15 signed-reply verifier/deadline and the subsequent clock
sample / owner-state update. It never verifies a signature, signs, accepts
a message, contacts an endpoint or writes owner state. It cannot confer
trust on the supplied typed values.

MRB1 contains five one-byte values (expected and received operation
Clock/Load/CompareAndSet, accepted, current and prior frontier present),
two u64 little-endian clock values (floor and received), u32 little-endian
reply schema, five 32-byte digests (expected/received namespace,
expected/received challenge, received request identity), and two packed
108-byte frontier observations. A frontier is its u32 schema, 32-byte
namespace, u64 generation, 32-byte previous, and 32-byte index, in that
order; unused frontier slots do not participate. This profile collapses
the original unobserved and observed-absent history states because the
retained pure predicate checks only a previously present value. A tail
of 1 to 8,192 exact public test bytes begins at offset 405; this is a
strict private subset of the original 65,536-byte frame bound, not a
replacement signed-envelope codec.

The original request ID is SHA-256 of its fixed ExactRequest domain,
big-endian u64 exact length, and retained opaque bytes. Checks preserve
the original grouped binding errors, clock prohibition of a frontier,
frontier structural validity, disappearance and regression/equal-generation
equivocation checks. The kernel returns a verdict only; the output byte
span never changes. Scratch must be at least 1,280 bytes and may hold the
request digest at offsets 1,168 through 1,199. Bad frame and insufficient
scratch are 100 and 102; an internal hash failure is 103. The original
signature, deadline and freshness checks and state/authority decisions
remain outside.

Tests compile exact original Rust predicates and complete serde public
types with the locked dependency toolchain, then compare the same typed
observations to both pinned HIA emitters. The reference request bytes are
inert canonical fixture data, not signed messages or network traffic.
