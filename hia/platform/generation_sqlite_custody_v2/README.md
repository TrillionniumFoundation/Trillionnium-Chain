# M12 held SQLite main-file identity qualification

For an existing, regular disposable journal, the observer retains one Linux
`O_PATH | O_NOFOLLOW | O_CLOEXEC` anchor across a real SQLite close/reopen.
It observes three distinct kernel identities at a sampling boundary:

1. `fstat` on the retained independent anchor, opened before SQLite.
2. `fstat` on the actual main database descriptor of the real SQLite handle.
3. `fstat` on a fresh no-follow `O_PATH` open of the current named entry.

The second observation is **not** a pathname `stat`. The observer accesses the
exact lock-pinned amalgamation's actual `unixFile.h` from the same translation
unit as SQLite. It first calls the public `SQLITE_FCNTL_FILE_POINTER` on
`main`, then requires that its methods are exactly the compiled-in
`posixIoMethods` and its VFS is the qualified `unix` object. It declines any
unexpected implementation, missing handle, failed system call, symbolic link
or non-regular file. The amalgamation, public header, upstream build and
dependency manifest are hash-checked; the compiled artifact's source ID and
exact bundled compile options are independently checked by the test.

The observer emits only the six raw device/inode values on a successful
sample. An independent HIA leaf compares all three pairs, requires a nonzero
inode, and otherwise returns 100 without publication. Its three-buffer
`f0` input is 48 little-endian bytes in held/actual/current order; output
and scratch stay unchanged. The qualification harness passes only actual
successful observations to the leaf. A caller-supplied matching frame is not
evidence of custody; there is no deployable receipt or data authority.

In contrast, the pinned Unix implementation of `SQLITE_FCNTL_HAS_MOVED`
compares a pathname stat inode with a cached inode (when its inode record
exists) and does not supply the actual descriptor's kernel device/inode
pair. It is not used here as an identity receipt. B45's regular file/size
observation and in-journal identity are independent from this check.

Both Direct and Selfhost run the gate against exact observations from two
unchanged Rust journal histories. Tests swap byte-identical, different-inode
copies before SQLite OPEN, after OPEN, and across actual SQLite CLOSE/OPEN
while keeping the independent anchor. They also check final-component symlink
and missing-entry refusal, same-inode restore, and untouched cold Rust logical
results. Matching original Rust recovery bytes on both copies are deliberately
insufficient: the retained physical custody distinguishes them.

This is observational coverage of an existing main file while the original
anchor remains live. The samples are not an atomic pathname lock; pre-sample
ABA or after-sample replacement is not excluded. It does not bind sidecars,
ancestors, foreign VFS, mount changes, process restart, system power loss,
durable journal epochs or later writes. It neither replaces the existing
provider ABI nor authorizes recovery/retry or production activation.

## Live WAL and SHM custody (additional, separate ABI)

On an existing disposable WAL journal, the same fixed observer can retain
independent `O_PATH | O_NOFOLLOW | O_CLOEXEC` anchors to both **already-existing**
sidecars. It starts one read-only SQLite transaction and returns the exact
stored event-head sequence (big-endian u64) and 32-byte root, keeping the
transaction open. This reads the raw V2 metadata, not the original derived
V3 recovery checkpoint. In the lock-pinned amalgamation, the active Pager's WAL
must own the actual main descriptor, and the WAL's live descriptor must be the
fixed Unix no-lock descriptor. The configured POSIX main file's associated
shared-memory node provides the actual SHM descriptor, with a checked owning
inode object. Rollback journal and in-memory SHM are not substitutes.

`sidecars.hepta` consumes exactly 144 little-endian bytes: main, WAL, then
SHM, with each occupying 48 bytes in retained/actual/current dev/inode order.
It accepts only three matching triads with nonzero inodes and three distinct
identities. The output and scratch are untouched. A missing sidecar, no active
read transaction, or an unexpected SQLite/VFS object returns no C observation.
The adapter releases both O_PATH sidecar anchors at successful SQLite close.

The live counterpart is the unchanged original Rust Settlement store holding
a real connection on each of two nonempty journals. It supplies its actual
V3 recovery checkpoint over a bounded pipe. Independently observed V2 event
rows match the C observer's stored head; independently sampled names match
both backends' qualification against the live descriptor observations. The Rust
holder rechecks the same checkpoint immediately before exit. Subsequent
cold reopen finds exactly the same checkpoint and unchanged main bytes.
Closing the native connection refuses further samples; closing the final Rust
holder removes both transient sidecars. Fault controls on the private HIA ABI
cover all fields, cross-role aliasing, zero inodes, and extent.

This is a momentary observation, not atomic namespace fencing, a WAL lock
attestation, durable restart custody, a new owner or a write/activation
decision. Read transactions can participate in ordinary SQLite SHM locking.
No persistence or production owner was changed.

## Original writer commits while the native read is held

`trnm_custody_read_head` reuses the fixed typed event-head query **inside the
currently held transaction**, finalizing the statement without ending that
transaction. `trnm_custody_end_read` executes actual read `COMMIT`; only on
successful autocommit/idle readback does it release the two sidecar anchors.
Subsequent head or sidecar requests refuse without writing output unless a
new held read has been started. The test separately closes and reopens the
SQLite connection to observe the advanced view.

`handoff.hepta` accepts a 552-byte comparison-only frame: three 184-byte
samples, each consisting of the preceding 144-byte physical identity ABI
followed by a big-endian u64 V2 event sequence and 32-byte stored event root.
The samples are ordered as before an independent append, while the same read
is still held after that append, and after an actual read COMMIT/CLOSE and a
fresh read. The two held samples must match completely; the fresh sample
must match all physical identities and show exactly one higher sequence
within the SQLite signed integer range, with a different event root. Both
buffers remain unchanged for acceptance and refusal. This is a narrow
comparison, not an authenticated receipt; the caller can supply fabricated
values, and the leaf does not itself establish transaction or path custody.

The isolated test runs the original Rust store in a separate process on each
of two original nonempty histories. It submits a real original Cancel for the
already-bound task and checks the actual new V3 checkpoint independent of
the HIA reader. While that reader still sees the old V2 head, an additional
read-only connection explicitly observes the committed new row and the
unchanged prefix. The existing native event hash recomputes the committed
event-chain value from the exact original input and raw new payload
independently on both emitters; this checks the stored root but does not
authenticate a caller or receipt. After read COMMIT and real SQLite close,
the fresh observation sees the exact new head on the same three physical
objects; after the Rust writer releases, an independently started original
cold read reproduces the new V3 checkpoint. These tests do not modify the
original Rust store implementation, deployed data or any default writer.

## Passive WAL checkpoint progress with a physically held reader

The private read-only observer can also report the pinned WAL reader's
actual SQLite read-lock slot and header maximum frame. It checks that the
local Unix SHM connection really holds the corresponding shared lock.
After read COMMIT the read-mark API refuses and leaves its output untouched.

`wal_checkpoint.hepta` is a comparison-only 488-byte ABI. It accepts three
unchanged 144-byte physical triad samples (original held, after the partial
checkpoint still held, and freshly opened after release), then the
two identical pairs of little-endian u64 slot/frame marks from the held
reader. The final 24 bytes hold two triples of SQLite little-endian i32
`busy, log_frames, checkpointed_frames` observations. For this bounded
same-WAL-generation case, both statuses must be zero, the positive WAL
log size may not change, the partial count must not cross the old reader
frame, and the completed count must equal the log size after release.
This excludes negative/absent and overflowing counts. No buffer is written
and a successful shape does not itself prove a transaction occurred.

Two distinct original Rust journals run separate unchanged store writer
processes and append real Cancel records. Another isolated Rust fixture
connection uses the same pinned bundled SQLite (not a store API) to execute
actual `PRAGMA wal_checkpoint(PASSIVE)` while the read is held and again after
its read COMMIT/CLOSE. Success of the first PRAGMA is not conflated with
completion: the old raw main pages remain visible without WAL, while the
full second checkpoint publishes the new raw main pages. The physical
samples, original Rust cold checkpoint, and both HIA emitters are checked.
No database write or checkpoint is exposed by the HIA observer; all write
activity is confined to the test fixtures. This does not represent a force
checkpoint, WAL/SHM replacement, durability guarantee, ownership transfer
or production recovery rule.

## WAL RESTART return versus the next original write

An ordinary read that actually holds a WAL-backed reader slot (not just
the main-file-only slot) can read the raw 32-byte header from its own live
SQLite WAL descriptor via the pinned Unix VFS. The sampler verifies the
stored SQLite header checksum, supported header/version/page size and
matching cached read salts. It refuses a non-WAL-backed or closed reader
and does not alter the WAL.

`wal_restart.hepta` consumes 408 bytes: the 144-byte physical triads plus
32-byte old header, the corresponding new sample, the raw on-disk
32-byte header after successful RESTART but before the next write, and
the two little-endian signed i32 checkpoint triples. It requires the
busy/incomplete attempt then a successful complete one on the same log
extent, identical physical file identities, an unchanged old header at the
intermediate point, and the original SQLite checkpoint sequence and first
salt each incremented modulo u32 by the next write. The random second salt
is not used as an identity or assumed unique. The two mutable buffers
remain unchanged. This verifies one finite comparison shape, not the
authenticity of observations presented by a caller.

The isolated fixture uses the unchanged Rust store to commit Cancel and
then Failure, holding the same WAL and SHM files. A second Rust fixture
connection uses the original lock-pinned bundled SQLite to request actual
`RESTART` with no wait. While the old reader holds backfill, it returns
busy; after an actual read COMMIT/CLOSE it completes, but the physical WAL
header is still the old one. Only the later Failure write rewrites the
header; an actual native read verifies that new generation on the same
three physical inodes, and original cold Rust reproduces its V3
checkpoint. Neither safe retries of business operations nor persistent
physical identity across restart follows from these observations.
