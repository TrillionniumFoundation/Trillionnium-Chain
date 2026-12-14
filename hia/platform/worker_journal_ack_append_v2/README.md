# Complete Ack append with authentic failure ownership

This is a new selection boundary for the existing complete Ack business path.
The frozen v1 clock, genuine HIA millisecond conversion, genuine HIA Ack JSON
encoder and complete append policy remain unchanged. A checked source extension
adds an exclusive diagnostic output and forwards it to append-v2. The borrowed
144-byte input format stays unchanged, including clock-before-allocation order.

Both the packet and borrowed functions return the fresh `WJAAO02` result. A
history UTF-8 or JSON error also transfers the same read-only append-v2 owner.
Callers obtain the original concrete Rust errors from those actual failed
bytes. Fixed example witnesses and failed-path rereads are unnecessary.

There is exactly one embedded raw reader/File image and one File statx cache
for Ack and its shared append entry. The clock and encoder use fresh private
symbol names so this capsule can coexist with retained older owners. A future
Log wrapper can call this same append-v2 entry without copying the reader/cache.

The retained original source contracts, artifacts and manifests are immutable.
Real-clock qualification executes complete original Rust functions; no clock
interception or process-memory alteration is part of this version's tests.
Successful sequential timestamps are checked against their real observation
bounds and exact written records; they are not falsely asserted to be equal
across two different calls.

Production activation, full Worker/node selection, allocator/unwind equivalence
and retirement are separate gates and remain unclaimed by this component.
