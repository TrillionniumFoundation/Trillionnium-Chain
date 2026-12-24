# Fixed in-memory original history CTE projection

This private fixture progresses past synthetic row transport: HIA opens its
own SQLite `:memory:` connection through the unmodified, independently
qualified TaskKernel provider. HIA creates the fixed `blocks` table and
inserts four fixed generated rows, enables `query_only`, begins a read
transaction, then prepares and executes the exact bytes of the frozen
Rust recursive ancestry SELECT. There are no accepted paths, SQL, data or
database/statement handles in the test input, just one of three fixed query
modes. It opens no database files and never borrows a Rust SQLite pointer.

HIA supplies all four binds (three 32-byte BLOB IDs and the original
INTEGER 64), checks the returned 11-column statement width, and requests
each current row's typed bytes before the next real `sqlite3_step`. It
retains at most four rows under the synthetic profile. Each of eleven cells
in SQL order is recorded as LE64 storage class, LE64 width, and exact raw
value (0 for SQL NULL translated from provider class 5; INTEGER 1 with
eight signed bits; or BLOB 4 with up to 64 bytes). Other types are outside
this fixture. A real empty result is distinct from absence of a projection.
The data output consists of an LE64 observed row count and those cells.
This interface does not check or publish an ancestor verdict or call
the separate HPF/HPT consumers.

The unchanged provider implements actual SQLite operations. The isolated
host loads the exact sealed HIA/provider artifacts and passes the finite
requests and exact replies byte for byte. It refuses any OPEN other than
the fixed `:memory:` and any PREPARE outside the exact ordered six
statements. It does not generate SQL, choose cells, parse the projected
rows, synthesize provider results, or acquire a session for the native
code. HIA stages only private bytes until the actual SELECT finalizes,
COMMIT finalizes, and CLOSE succeeds. Fixture mode three is a private
refusal before opening. The host reset must observe zero leftover resources
before returning a successful projection. The fixture does not inject
post-open SQLite finalize or close failures. The literal SQL over HIA machine instructions is checked
at the actual mechanical PREPARE boundary, including frozen CTE bytes.

The locked unchanged Rust harness independently makes the equivalent
in-memory fixture with typed bound inserts, runs the same captured
original CTE, observes original current-row values, and also calls the
original private read against the same snapshot as a control. Direct and
Selfhost each compare all three exact typed outputs and observe
mechanical lifecycle. There is no production integration, filesystem or
VFS migration, underlying SQLite engine replacement, packet read, work,
authority, or active Node state.

    python3 -B -m unittest -v hia.tests.test_node_history_cte_acquire

## Separate original-64-row profile

The separate `history_cte_acquire_64.hepta` entry shares the checked
continuation with the four-row entry. The new fixture uses a fixed
67-row in-memory seed (IDs 0–66) and the same original literal SELECT
with the same actual bound INTEGER limit 64. It reads 64 rows down
toward genesis, a shorter three-row run toward ID 63, and an empty run
at ID 66. The full result is bounded by the original SELECT although
more than 64 ancestors exist. The original Rust comparator checks that
the full batch's continuation cursor is ID 2; neither native entry
publishes a cursor or verifies ancestry. The host still forwards typed
values only, and the immutable original receives an independently
seeded fixture through typed binds.

Only this new fixture accepts a 65,536-byte exact owner buffer: the
4,096-byte prefix, 8-byte projection count and at most
64 × 11 × (16 + 64) bytes of cells fit. Its separate host allows at
most 832 provider calls, above the actual full transcript of at most
793 calls, and the only changed admitted SQL literal is fixed fixture
setup. The earlier entry still requires exactly 8,192 bytes and its
host still stops at 100 operations; its original test is unchanged.
The helper extraction changes physical ELF bytes, which are
requalified on both stock backends. Neither profile changes provider
rules, compiler limits, privileges or settings.

    python3 -B -m unittest -v hia.tests.test_node_history_cte_acquire_64 hia.tests.test_node_history_cte_acquire

## Failed step

For both private acquisition profiles, an exact scalar `SQLITE_INTERRUPT`,
`SQLITE_BUSY` or `SQLITE_LOCKED` step reply selects a native failure
continuation. It finalizes the currently owned statement, accepts normal
finalization or the same remembered failure status, and closes the owned
database. Closing an open private SQLite transaction discards it. This
path neither retries nor schedules COMMIT and never publishes staged
rows. A malformed or mismatched finalization reply or a failed close
still returns refusal; the host's process-local reset remains the safety
net. Other provider errors retain their previous behavior.

The deterministic transcript test exercises both stock machine backends
and both buffer profiles. It covers each recognized failure before and
after a staged row, a close error, malformed and mismatched replies, and
normal empty-result publication. It does not create real SQLite lock
contention or replace the independent locked-Rust parity tests above.

    python3 -B -m unittest -v hia.tests.test_node_history_cte_interrupt

## Separate read-only handoff to the private fold

`history_cte_frame.hepta` takes an immutable `HCA00001` envelope: a
reserved zero word, the existing HPF window limit and seed count, start,
after and genesis IDs, the seed IDs, and the unchanged CTE stream including
its row count. The input is at most 65,536 bytes with at most 64 rows;
the work argument is empty. It checks all 11 cell extents per row and the
append-only stream's exact end before writing. It preserves admitted NULL,
INTEGER and BLOB bytes exactly; only the directory and payload order change.
Column types, original ancestry error precedence and link semantics still
belong to the existing fold, not this converter.

On success, the converter writes an LE64 exact frame length followed by
the complete `HPF00001` frame. Cost in output space is the input envelope
length plus 32 bytes per row, including the length word. Invalid framing
or short output leaves output untouched. An immutable slice of that framed
output is passed to the fold in a **separate** call, with separate byte loans.
There is no alias, borrowed mutable view, or single-call provider and fold.
The test compares against independent fixed SQLite rows and the original
field order; the locked-provider acquisition test also composes the three
stages from the actual provider projection without host reconstruction of
the typed columns. It does not bring live Node or SQL paths into HIA.

    python3 -B -m unittest -v hia.tests.test_node_history_cte_frame


## Single native frame and fold call

`history_cte_fold.hepta` accepts the same immutable `HCA00001` input.
The final result uses the original fold's cursor, window, counts and status;
the caller supplies a distinct private frame work buffer of at least
`input bytes + 32 × rows`. After framing, HIA takes an explicit read-only
loan of that work buffer. The shared fold receives the exact logical extent
`[8, 8 + framed length)`, irrespective of spare work capacity. Separate
512-byte scratch is allocated and released inside HIA, and both loans end
before return. The ancestry validation and output writes are the
same named routines reached by the standalone frame and fold entries.
Malformed data, short final output, or scratch allocation refusal cannot
publish a partial result. Private work may already contain an intermediate
frame when a later fold fails.

Both stock backends compare success and refusal bytes with the existing
separate fold, including full and short walks, seed windows, exact/spare
work, and short output. The locked-provider 64-row acquisition comparison
also exercises the single frame/fold call on the actual SQLite projection.
Acquisition is still a separate continuation: this is not a claim that the
fold executes while the provider holds the original read transaction,
and it brings no active Node, arbitrary paths or commit authority into
the private entry.

    python3 -B -m unittest -v hia.tests.test_node_history_cte_fold

## Private held 64-row acquisition and fold

`history_cte_acquire_fold_64.hepta` is a separate finite continuation. It
uses the existing three borrowed spans: an unchanged provider reply (initially
one fixed fixture mode), the exact 65,536-byte operation-local continuation,
and an empty spare. No caller-provided SQL, IDs, handle, or extra provider
operation is accepted. The earlier four- and 64-row acquisition entries remain
separate and publish their original projection format.

After the provider confirms successful SELECT FINALIZE, but before HIA
requests COMMIT, the continuation frames its staged typed bytes with its own
fixed fixture IDs and invokes the existing HCA-to-HPF fold. Three bounded
internal Owners hold the envelope, frame and returned fold; the reused fold
has its own bounded 512-byte scratch. Scoped loans end and Owners drop before
a provider command is returned. The fold result (72–584 bytes) remains
private at continuation bytes 2,048 onward; the publication length stays zero.
On successful COMMIT and exact successful CLOSE, HIA moves the exact result
to byte 4,096 and writes the publication length last. The host forwards only
the frozen provider operations and observes release; it does not fold, parse
or reorder projected columns. “Private” here means the carrier does not send
the bytes as a result; the isolated carrier owns its continuation memory.

An empty query returns the original fold status 40 only after an exact
successful CLOSE, without COMMIT, and with no published bytes. Other fold
errors return refusal 100 after CLOSE. Close errors, refused or malformed
COMMIT replies, malformed SELECT completion, and the original lock-error
cleanup cannot publish. The existing process-local reset remains a safety net
for provider failures without a clean terminal continuation. This fixture
does not migrate a persistent database, active Node, case-general caller,
scheduler, or production history endpoint.

The stock transcript test witnesses pre-COMMIT staging, post-CLOSE exact
publication, and malformed/failing lifecycle edges. The separate original
test uses the workspace-checksum-locked Rust fixture and provider to compare
full 64-row/3-row folded outputs plus the empty refusal. It must pass in
qualification; system SQLite smoke results do not replace it.

    python3 -B -m unittest -v hia.tests.test_node_history_cte_held_fold_64

The same locked-provider test separately runs the unchanged native fold
against a single disposable WAL file. Its fixture carrier maps only the
verified synthetic open request to its own fresh file and sets the Node's
5-second busy timeout using the existing provider ABI; it forwards every
native SQL request and SQLite reply. A distinct peer process holds an
ordinary write transaction. Real `SQLITE_BUSY` on the fixture's first write
returns no fold and native FINALIZE/CLOSE leave zero handles for reset.
After the peer rolls back, a fresh continuation retries on the same inode.

Once HIA has finalized SELECT but before it sends COMMIT, the peer commits
an unrelated marker. A TRUNCATE checkpoint reports a busy held snapshot and
uncopied frames. After acknowledged COMMIT and CLOSE, the exact folded bytes
match the retained three-row result and the checkpoint succeeds. The test
reopens the file and confirms the peer's committed marker. The witness does
not open a Node database, add provider operations, or move the retry policy
to production.
