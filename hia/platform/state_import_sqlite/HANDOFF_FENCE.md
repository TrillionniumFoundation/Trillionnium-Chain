# M13 native handoff fence transaction

`handoff_fence.hepta` implements the retained original
`SqliteMigrationHandoffStoreV0::fence_v0` transaction for the private handoff
record profile admitted by `handoff_read.hepta`. All six original phases and
their fenced forms are admitted. The result preserves every original optional
field, sets the state to `Fenced`, replaces the nonzero reason digest, advances
the revision once, and recomputes the original canonical record digest.
Re-fencing advances the revision again, as the original method does.

This component executes as stock pinned Selfhost HIA. Its only external calls
are the existing TaskKernel provider's mechanical SQLite, path observation,
open, close and fsync operations. The disposable host forwards requests and
owns the provider allocation; it does not choose SQL or bindings, compute the
record or its digests, decide transaction success, or supply a root-validation
success flag. The original Rust owner remains an independent differential
reference and fixture constructor.

## Transaction and publication

The initial private input is a 32-byte nonzero reason followed by the canonical
absolute owned database path. The path is between 2 and 512 bytes. Both private
continuation buffers are exactly 1 MiB. On each continuation, the input is the
exact response from the preceding provider request. Status 198 requests the
next mechanical operation. Status 100 publishes no result. Status 0 publishes
the complete original projection at continuation offset 4,096: the big-endian
SQL revision, SQL digest and original encoded handoff record.

HIA performs the following sequence:

1. Apply the existing native path and sidecar predicates, then open the exact
   existing SQLite path with `READWRITE | NOFOLLOW`. Check the original
   application ID, user version and sole named table; configure and verify WAL
   and `synchronous=FULL`; install the original 250 ms busy timeout.
2. Start `BEGIN IMMEDIATE`. Read the singleton revision, digest and record in
   this transaction. Validate the original byte framing, revision linkage,
   phase-specific optional fields and canonical digest. The profile includes
   CutoverAgreed and RuntimeReady linkage and their fenced forms.
3. Construct the next record entirely in native HIA. Preserve the preceding
   fields, replace the fence reason, and increment the revision. Refuse a
   preceding revision of `i64::MAX`; the original writer casts that next value
   to a negative SQLite integer and its table constraint rejects the update.
   Retain both predecessor and successor bytes until the final readback.
4. Bind the five parameters of the original compare-and-swap statement:

   ```sql
   UPDATE migration_handoff_record_v0
   SET revision=?1,record_digest=?2,record=?3
   WHERE singleton=1 AND revision=?4 AND record_digest=?5
   ```

   The parameters are the new revision, digest and record, then the held
   predecessor revision and digest. Require an actual SQLite changes count of
   exactly one. Commit the transaction and complete
   `PRAGMA wal_checkpoint(TRUNCATE)`. As in the original `execute_batch`, the
   checkpoint's busy tuple is not itself a SQLite failure.
5. Close the SQLite connection. Open the database file, fsync it, open its
   parent directory, fsync the parent, close the parent, then close the retained
   database descriptor. The file opens use `O_CLOEXEC`, as Rust's `File::open`
   does on this Linux target. Each outcome is an actual provider result.
6. Repeat path validation and open a fresh SQLite connection. Read and validate
   the complete record in a fresh read transaction. Compare every projected
   byte to the retained native successor, commit the read transaction and close
   the connection. Publish only after this final close succeeds.

A refusal before the write commit leaves the transaction uncommitted. The
provider owner reset finalizes retained statements and closes the connection,
allowing SQLite to roll it back. A refusal after a successful write commit
does not undo that commit. A failed fsync or a different final readback yields
no successful result even when the new record remains visible on cold reopen.
The caller must resolve that outcome by reading the store; retrying a fence is
a new revision, rather than an idempotent replay.

## Actual differential and failure evidence

Run with the pinned native compiler and populated offline locked Rust cache:

```sh
python3 -B -m unittest hia.tests.test_state_import_sqlite_handoff_fence -v
```

The test builds the unchanged original StateImport crate and its bundled
SQLite provider. It constructs all six phases by calling the real original
methods, performs the original and native fence on separate SQLite files, and
compares complete original cold readbacks. The test also covers re-fencing,
zero reasons, corrupted checksums, a wrong application ID, signed revision
overflow and refused missing or symbolic-link paths.

Concurrency evidence uses actual other connections and processes. An original
writer attempting a fence while HIA holds `BEGIN IMMEDIATE` must receive a
locking failure. A held reader retains its old snapshot while the native
writer commits and performs fresh readback. A separate original writer that
advances the record after HIA's successful COMMIT must cause HIA's final exact
readback check to refuse publication; the peer's committed revision remains.

The fsync failure cases close the actual retained descriptor immediately before
the provider calls the real OS fsync. The provider therefore returns `EBADF`;
no response or success boolean is substituted. The COMMIT failure case closes
the actual SQLite WAL descriptor after the row update and immediately before
SQLite attempts the COMMIT write. The real SQLite call must return
`SQLITE_IOERR`; provider cleanup and original cold reopen must retain the
complete predecessor. Separate disposable processes
are killed with SIGKILL after the actual row update, successful COMMIT, file
fsync, and parent fsync. Original cold reopen must see the predecessor only
at the pre-COMMIT cut, and the complete successor after COMMIT. These are
process interruption tests, not a simulation or proof of physical power-loss
durability.

## Boundary still retained

The input and continuation are owned private qualification data, not a network
message or authorization token. The path profile is bounded and follows the
original path observations; it does not establish descriptor-relative,
race-free directory custody. The handoff reader's transition-valid structural
profile deliberately rejects some inconsistent optional-field combinations
that the original generic Fenced decoder can accept. This component therefore
does not claim general decoder parity for arbitrary synthetic records.

This slice supplies the fence transaction, including its original CAS,
commit, checkpoint, file and parent sync, fresh readback and publication
boundary. Other handoff write APIs, verified install ownership, general
application-state-root recomputation, production wiring, signed finality and
the full StateImport retirement gates remain separate work.
