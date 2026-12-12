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

A second case forks above a real height-one common ancestor. It detaches two
blocks newest-first and attaches three oldest-first, and checks the five
exact ordinal/kind/block tuples on a newly opened read-only connection.
While the original writer has staged the target, a separately held SQLite
WAL read transaction still sees every pending-state table fact. A native
refusal changes only the typed comparison input. Cold state is unchanged,
and the test explicitly retries that confirmed rollback using matching rows.
The held reader remains on its old snapshot even after the retry commits;
a fresh reader sees the five events, target/generation/slot, and completed
intent, and the previous generation's events are preserved.

The bounded retry is a test of the original owner after a verified rollback.
It is not automatic retry guidance and says nothing about ambiguous COMMIT
or a production cutover.

The five-row fixture additionally exercises the
[combined native fence](../src/node/REORG_PUBLICATION_FENCE.md). The original
Node still runs its earlier integrity checks; the private HIA comparator
then consumes the actual staged active and reorg metadata plus event rows.
Changing only the expected cursor returns status 2; changing only the
expected event returns status 1. Each is independently verified rolled back
before the matching request returns status 0 and commits.

A separate run uses the original `published` fault cut after the native
comparison returns 0 and the original SQLite transaction commits. The
original activation returns a test error instead of a success response.
After that original test process exits, a different process first opens
the retained temporary database read-only and verifies all table facts and
both event generations. It then opens the unchanged authenticated Node,
checks the completed intent, and calls the original recovery path with no
native observer armed. Active tip/generation/slot, exact ordered events,
and the full typed table digest must remain unchanged: recovery does not
re-publish. The temporary database path and typed expectations go only to
the original Rust reader, never to HIA.

This tests an observed post-COMMIT error and cold restart. It does not
simulate power loss, an uncertain SQLite COMMIT outcome, or automatic
retry advice.
