# Private ordered reorganization publication event readback

This native comparator implements the equality portion of the original Node
publication's `check_events_with_progress`: actual selected event rows must
have the same count, order, ordinal, kind, and 32-byte block identity as the
expected ordered staging rows. No new ordinal, kind, or block restrictions are
imposed. SQL row selection and progress callbacks remain with the original
owner.

Private HIA ABI: two one-byte row counts (expected, actual), followed by the
expected rows then actual rows. A row is 48 bytes: little-endian u64 ordinal,
little-endian u64 kind, and exact 32-byte block hash. Counts are each at most
64, a limit of this private qualification transport, not the Node. The input
must have the exact computed length. Status 0 means equality, 1 means unequal,
and 100 means malformed or outside this transport envelope. The output and
scratch spans are untouched.

The differential compiles the pinned Rust/Cargo owner in a disposable workspace
and invokes the original non-genesis fork test, including its actual cuts and
cold reopen checks. A test-only observer after the unchanged publication
comparison collects rows before COMMIT. Typed expectation controls represent missing/extra rows and
ordinal/kind/block substitutions. The exact Rust comparator reruns the real
SQL read on the same transaction and refuses each control. No synthetic row
is written, so the original authenticated read scope stays intact. Both pinned native backends validate the
captured original rows and refusals; native invocation is offline differential,
not a pre-COMMIT veto in the original process and not publication authority.
