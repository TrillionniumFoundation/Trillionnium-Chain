# Private legacy KV delta application

This HIA operation replaces only the per-row value selection and exact
preimage comparison in the tested legacy branch of the original
`store.rs::apply_delta_with_progress`. It projects attach (expect before,
emit after) or detach (expect after, emit before); absence is distinct
from a present zero-byte BLOB. It does not interpret or claim authority
over the stored value bytes.

The private `f0(readbuf, mutbuf, mutbuf) -> u32` wire is `KDA1`, one direction
byte (0 attach, 1 detach), then little-endian u16 lengths for actual KV,
before and after. Bytes of present values follow in that order. Length
65,535 denotes absence and each present span is at most 4,096 bytes. A return
of 0 selects delete; 1..4,097 selects a present value of length return minus
one and emits its exact bytes. Status 65,536 is preimage mismatch, 65,537
malformed frame, and 65,538 short destination. These failures, and delete,
leave destination and scratch untouched. Capacity is checked only after exact
preimage comparison. This bound is a private profile, not a claim about all
legacy values; the original unrestricted route remains unmodified.

The locked Rust fixture uses the exact original apply method and the exact
legacy SQL read branch. Its alternate copy replaces only value direction,
preimage equality, and result projection with the stock Direct or Selfhost
call on already typed bytes. String/SQLite type checking, progress,
affected-row checks, SQL order and transaction ownership stay in the
original caller. Real WAL compares forward and reverse commits, a cold
reopen, rollback after earlier writes in each direction, cancellation
and the original SQL type and row-count errors. No live Node activation,
unconditional reverse recovery, or old stack retirement is qualified.
