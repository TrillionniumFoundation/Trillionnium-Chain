# Independent cold readback after an atomic two-event SQLite append (M12)

The checked native batch runs two inserts and one metadata CAS in one
BEGIN IMMEDIATE, then physically commits and closes the write connection.
The writer CLOSE no longer publishes success. Native HIA retains the precise
preflight pathname, opens a new read-only, no-follow SQLite connection on it,
and runs the existing exact metadata/schema observation transaction.
It compares the pinned journal, exact configuration, final sequence and
final root, and exposes the 40-byte candidate only after the fresh physical
read closes. The private carrier allocates an independent provider owner
for the second connection.

Both pinned HIA emitters use exact genuine original rows and the locked
original Rust cold observer. Cuts before commit preserve the old checkpoint;
cuts after COMMIT, after the write CLOSE, after fresh OPEN, or after the fresh
CLOSE but before native publication preserve the full durable batch while
returning no success. A physical actor changes only the root in one fixture.
In another, after a valid batch of the first two events, it advances the
journal with the exact third original event. Neither case may acknowledge
the older proposed head; the genuinely evolved head matches the original
cold observer.

This is finite two-event structural/hash-checked atomic write plus a
point-in-time final-head check. It does not demonstrate arbitrary replay,
recoverability or authorization to retry, path-swap resistance, or
production activation.
