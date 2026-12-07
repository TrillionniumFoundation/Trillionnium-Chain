# Disposable original publication with live native comparison

The locked Rust/Cargo test archives the pinned original Node and adds one
test-only observer after the unchanged ordered event readback, inside the
open SQLite publication transaction and before COMMIT. The observer sees
the actual staged target, generation, slot, done bit and selected event rows.
A separately built pinned HIA child receives the exact rows and returns the
unchanged request plus its status. The original disposable test requires a
bounded, correctly bound response. Production builds do not include this hook.

Both pinned backends are run against a real three-event reorg on the original
authenticated Node. Matching rows return native status 0 and the original
owner commits; an altered typed expectation (never a SQLite mutation) returns
native status 1 and the original owner rolls back its staged publication.
A cold read-only connection verifies the full real table facts, active head,
generation, state slot, and reorg done bit. For refusal, all table facts
must match the captured pending state from before publication. Successful
publication and normal checkpoint recovery still execute the original owner.

The test proves a disposable pre-COMMIT veto, not a production owner,
service deadline, independent SQLite authority, or production activation.
