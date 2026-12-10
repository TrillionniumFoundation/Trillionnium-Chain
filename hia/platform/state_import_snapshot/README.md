# Native SQLite snapshot custody

This component joins the existing checked SQLite digest scan and the complete
private streamed target-row owner in one native process. HIA chooses every SQL
continuation, constructs every row command, verifies the retained rowset against
the same transaction's metadata, and controls publication. Its mechanical
carrier moves actual bytes, calls the one native production provider, allocates
private buffers and copies an authorized result. It has no column parser, row
acceptance callback, caller-supplied hash result or caller-writable owner state.

This is an implementation candidate. Source admission and a successful build
do not certify the runtime. Actual semantic qualification, physical controls and
remaining adapter methods must be reported separately. The existing row-stream
full physical gate remains mandatory and unchanged.

## Ownership and publication

The first nonempty invocation takes exactly the checked scan's input: 64 ASCII
plan-hash characters, 64 ASCII schema-hash characters and the original path.
The existing path preflight runs before SQLite OPEN. The provider is the actual
HIA provider plus native ABI witness and pinned SQLite amalgamation; the old C
project provider is only an original oracle and is rejected by this builder.

After metadata's statement has been finalized, the coordinator privately
creates a target-row builder with the checked expected count. Each checked
header supplies its retained namespace/key and declared value width to the
native stream owner. Each checked BLOB supplies at most 65,536 actual bytes.
The native stream ticket and exact received offset stay in private coordinator
state. A complete row is finished before the queued SQL STEP resumes. A zero
length value follows the same start/finish lifecycle without a chunk.

At SQLITE_DONE, the scan must already have accepted the complete ordered rows
digest. The coordinator then consumes the native seal operation's new handle
and verifies actual row info: target kind, expected count, actual count, sealed
state and the 32-byte target digest. This sealed candidate remains private
through statement FINALIZE, COMMIT, COMMIT statement FINALIZE and database
CLOSE. Publication requires the original phase18 successful close and exact
489-byte metadata projection. A later failure destroys the candidate and resets
the real provider without publishing metadata or a readable snapshot.

The exported object holds one immutable snapshot. It cannot be reopened to
overwrite its metadata. Metadata and complete rows are read from this same
private object. Every returned result is a separate allocation and can outlive
the object. It must be released exactly once with the paired result-free entry.

## ABI

[abi.json](abi.json) is the exact versioned wire and buffer contract;
[public.h](public.h) declares the four opaque-context entries. Internal HIA step
functions, provider continuation spans, row tokens and carrier names are hidden
by [exports.map](exports.map).

The public input maximum is 640 bytes: 128 expected-hash characters plus the
existing 512-byte path maximum. This bound is checked before the carrier copies
the external input. It does not cap row output. A retained maximum row reply is
16,843,000 bytes, including namespace, key, value, row hash and wire headers.

After open completes, a query is exactly `SNPQ0001` followed by two little-endian
u64 values: operation and argument. Operation1 returns metadata with argument0;
operation2 reads the unsigned row index; operation3 closes with argument0. Empty
input also requests close. A closed or failed object cannot supply rows.

Metadata and close use `SNPR0001`, then operation, status and payload length as
three little-endian u64 values. Successful metadata contains the exact original
240-byte metadata layout. A row read returns the original native `SVPR0001`
reply, including its actual status, full row bytes and row hash. Out-of-range
indices retain the real row owner's status86. A successful carrier return only
means it returned an explicit response; the response status remains meaningful.

The coordinator's SQL state and work are separate exact1MiB buffers. New private
controls occupy state900000..900127; row command bytes occupy at most
900256..966007; the small public response occupies970000..970271. Retained tuple
coordinates belong to the separate work buffer. No range overlaps existing SQL
state, saved expected binding, SHA context or metadata. Row arena, output and
captured row-command input are independent allocations. A relocation retry can
only repeat the same pending row command, never an already consumed SQL step.

## Cleanup and refusal

The HIA coordinator, rather than the carrier, constructs row close26. It checks
the actual close reply and zero live-resource fields. The row image has already
zeroed its entire arena at dispatch4. The carrier preserves the real64-byte
reply in a freshly cleared provider-response buffer and erases the entire row
output mapping. HIA then requests the real provider reset, consumes its actual
eight-byte resource count, and zeroes SQL state and work.

An ordinary close succeeds only when the actual reset count is zero. A failed
scan records the real cleanup count and produces an explicit refused response.
The first successful close contains that eight-byte count. Repeated close has
an empty payload and does not claim that another provider reset ran.
Malformed internal replies, unexpected native transitions or carrier allocation
failure permanently invalidate the context and publish no result. The
destructor requests the HIA close path, releases its response and physically
erases/releases the private allocations. Calling the destructor alone does not
constitute observable successful close qualification.

## Source provenance

The row image imports the unchanged streamed owner and exact named dependencies.
The coordinator imports the unchanged checked digest scan policy through
[checked_scan.hepta](checked_scan.hepta). Its only difference from the existing
checked entry is the function declaration `f0` to `sp_checked_scan`.
[checked_scan_binding.json](checked_scan_binding.json) pins the original file,
and the builder rejects any additional body difference or changed dependency
graph. This explicit delegate permits the new private composition without
rewriting or silently aliasing the existing standalone entry.

The readable mechanical assembly and its source emitter are captured separately.
The builder normalizes only admitted empty object sections, passes the literal
object emitter through the pinned HIA compiler, executes that build-time emitter,
and requires byte equality with the reviewed mechanical object. It links only
the two captured HIA business images and one verified production provider.
Public exports are checked exactly. All source bytes and build commands are
retained before and after the build.

## Qualification scope

[qualify.py](qualify.py) builds the actual locked original Rust reference and
production provider, captures the native source graph, and requires three actual
controls: the public custody corpus through the four opaque entries, the
held-WAL interleave on those same freshly built production objects, and the
unchanged complete streamed-row qualification. Its v3 report returns
`SCOPED_CONTROLS_PASS` only when all three controls and the final source fence
pass. A failed or unavailable later control makes the scoped result FAIL even
after earlier controls succeed. Separate nested reports retain each control's
actual observations.

The qualification-only [WAL observer](qualification/README.md) links the three
captured production objects with a transparent provider observer. The observer
pauses the real reader after metadata is pinned and allows the actual original
Rust writer to commit. It does not replace provider results or choose business
continuations. The original production library retains its exact four public
exports. The isolated worker must exit successfully with no live owned process
group; its source, object and provider identities remain bound to this run.

The unchanged [streamed-row qualifier](../state_import_row_stream/qualify.py)
executes all ten controls, including the real kernel mapping growth and
allocation-refusal cases. Its complete semantic and physical execution must
pass, retain all 22 original oracle cases and three SQLite cases, and use the
same captured row source bytes and production provider as the snapshot build.
The final fence rechecks the stream inputs and native image bytes. These are
controls of the existing streamed-row owner; the snapshot's own carrier,
allocation and late-failure obligations remain separately required.

[strict_qualification.json](strict_qualification.json) lists all eight required
controls for the full snapshot gate. Actual public custody, held-WAL and full
stream-gate evidence can mark only those three controls PASS. The remaining
five controls are explicitly `NOT_EXECUTED`: native arena relocation, native
allocation failure, late SQLite failure, guarded carrier lifetimes, and
negative source integrity. The strict result remains FAIL, with explicit false values
for full snapshot qualification, physical qualification, production-node
qualification and Rust retirement. Missing evidence never defaults to PASS.

The required semantic corpus compares real original Rust snapshot exports with
metadata and every complete native row, including empty tables and values of
0,1,65,535,65,536,65,537 and16,777,216 bytes. It must cover repeated reads, retained
results across destruction, missing rows, invalid public frames, immutable
metadata, independent owners, path refusals, corrupt persisted metadata/rows,
and real cleanup after refusal. A held-WAL interleave must establish that an
original committed successor cannot mix with the predecessor snapshot's rows.

The physical qualification remains distinct: actual mapping relocation/failure,
unpublished failure during late SQLite cleanup and carrier lifecycle controls
cannot be replaced by a source assertion or a supplied success flag. A local
scope that excludes those controls must say `NOT_EXECUTED_BY_AUTHORIZED_SCOPE`
and cannot claim full qualification. The full100M count bound is retained; a
count admission check does not demonstrate100M-row capacity.

This component does not recompute persisted application `state_root`, verify
source finality, implement the original adapter's entire Clone/write API, or
close the full persistent-node production gate. Original path predicates are
preserved without a descriptor-race guarantee.
