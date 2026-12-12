# Private reorganization lifecycle readback selection

This HIA v8 kernel checks the original Node's exact equality predicate
between a typed reorganization reservation and the lifecycle row already
selected inside the original Rust owner. It observes operation and cursor
options, old/target tip, generation, slot, root, owner context, outcome,
and equal UTF-8 reason bytes. It does not select SQLite rows, perform
reorganization or cancellation, compare-and-swap, grant CPU authority,
or choose an active chain. No production route changes.

The disjoint test ABI takes fixed 544-byte `RCL1` input and two unused
output/work spans. The header is magic,
three 0/1 flags (expected operation, expected cursor, observed cursor),
one reserved zero byte, two reason byte counts (each at most 96), and
six reserved zero bytes. Expected then observed rows each contain
little-endian operation i64, two 32-byte tips, little-endian generation
and slot u64, two 32-byte root/context identities, little-endian outcome
and cursor u64, then the 96-byte fixed reason slots. Absent cursor payload
and reason padding never affect the original comparison. An absent
expected operation cannot match an existing row. Status is 0 equal,
1 unequal, or 100 malformed. No memory writes are made.

The locked test compiles the original Node in a disposable workspace
and copies the original pinned comparison verbatim as a second test-only
observable predicate. The only observation in the original body follows
the original SQLite lookup; the exact original guard, transaction, and
test bodies are unchanged. It compares real readbacks and separately
labeled in-memory mutation controls for all binding fields on both
stock x86-64 backends. None of the synthetic fields enter SQLite.

The locked test invokes five unchanged original owner tests. The captured
row comparisons cover actual pending, published and cancelled states,
including the original Legacy and AuthenticatedV1 fixtures. Readbacks
match the original predicate for 25 real rows, 257 typed comparison
controls, and six malformed ABI cases on each pinned HIA backend.

## Disposable coexecution at the original transaction boundary

A separate test compiles the exact original bodies and invokes the same
finite HIA predicate through a bounded child exchange. The Rust owner
does both original cancellation writes first and compares the exact
in-flight row before COMMIT. The test-only observer checks that SQLite
is not in autocommit and that the selected row has the original outcome,
cursor and reason. The child must return status 0 and echo the complete
request; wrong identity, missing reply and deadline are independently
refused. The uninstrumented Rust publication and owner routes are not
modified.

Legacy and AuthenticatedV1 runs compare pre/post active state and cold
read-only database receipts. The accepted pair commits only the original
cancellation; each refused pair rolls back both staged cancellation
writes and preserves the preexisting pending evidence. The two-second
test transport deadline is not a service-level budget, production
timing result or runtime availability claim.
