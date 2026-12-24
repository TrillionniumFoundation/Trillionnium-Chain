# Require Snapshot-owned arena and allocation evidence

The canonical Snapshot qualifier requires five actual sequential controls:
public custody, held-WAL interleave, the unchanged complete RowStream gate,
Snapshot-owned arena relocation, and Snapshot-owned allocation failure.
The last two controls now execute on the real Snapshot production objects.
This closes these two specific obligations. Strict Snapshot qualification
remains **FAIL** with three separately named controls still open.

## Final actual execution

The execution step read from the required Snapshot workflow group ran all ten
methods without failures, errors or skips in 394.424018223 seconds, including
the local producer preflight. Its parent is
180da966de2f875953e57f05a47f9fd222135657. The sole-plan entry and its one reviewed
PQ plan pin were fixed before this run. All 4462 global source inputs and all
eleven changed owner/qualification files were identical before and after.
The complete positive qualification took 127.786063480 seconds.

The [actual control receipt](actual-controls.json) records five PASS controls
and four correctly refused executions. The shared component result contains
nine real native builds: two direct and seven selfhost. Production provenance
and raw-log validation pass, with the pinned cold-qualified compiler and all
five unchanged original Rust oracle executable fences. The shared runner
records eight actual returned native calls. These counts refer to its own
instrumented component collector, not every internal Snapshot call.
See [actual build validation](actual-build-validation.json).

Unchanged original-reference policy preparation and locked dependencies are
reused from the preceding shard execution with their identities recorded;
this is not a fresh cold preparation. The local run retains the original
20-minute workflow cap and the original per-control limits. It does not
certify hosted timing, lineage, or the other 36 mandatory jobs.

## Transparent observation of the actual Snapshot

The qualification observer links the exact snapshot-driver-public.o,
coordinator-named.o and rows-named.o from the actual successful Snapshot build.
The production library, driver, HIA functions and SQLite provider are unchanged.
Wrappers preserve all six original argument registers, real return bits and
errno around observation. The callback receives values; it cannot replace
the saved calling frame. A missing observer dispatches directly to the real
entry. The observer does not construct SQL replies, choose business branches,
return fake allocation failures, or make private state writable to callers.

Every new observer, ABI, export-map, builder and control input is captured by
the unchanged production source collector. The final outer Snapshot fence
also re-reads all 247 physical inputs observed by the actual workers:
production images and objects, provider, original references, compiler,
tracer and qualification source. Drift downgrades earlier PASS records and
prevents scoped admission. This finite source fence does not itself close
the broader negative-source-integrity matrix.

## Five actual mapping relocations

Six complete rows are generated and checked by the actual original Rust
reference, including the complete 16 MiB payload. The Snapshot makes eleven
public calls. The native heap moves at 64 KiB to 128 KiB, 128 KiB to 256 KiB and
256 KiB to 32 MiB; native output moves at 4 KiB to 128 KiB and 128 KiB to 32 MiB.
All five mremap calls actually return a different mapping. Their exact
arguments and return addresses match the raw kernel traces.

The fixture places only real PROT_NONE mappings in otherwise free address
ranges with MAP_FIXED_NOREPLACE, and releases only guards it actually created.
It never replaces an existing mapping. Each observed move retains every byte
of the old mapping, its pending-owner records, received count and complete
SQL continuation/work state. The immediately following native row call retries
the same captured command with only the grown pointer/capacity changed;
no provider or coordinator call consumes SQL between those calls.
Every retained row and original metadata comparison passes.

The unchanged strict requirement is to retain pending offsets across reachable
growth, not to dynamically manufacture a nonzero pending relocation.
There are 267 real nonzero-pending observations, while the growth observations
have pending zero. The [source-bound reachability record](reachable-growth-source-proof.json)
and the ABI bind all eighteen native source/include/carrier files and complete
81 coordinator plus 68 row function rosters. The driver starts output at 4096
and only grows it; sr_start refuses an existing pending owner before reserve
and reserves the complete row before installing pending state. Chunk/finish
reuse existing allocations; append/seal refuse pending; immutable get occurs
after transfer. Thus the actual growth cases preserve reachable zero pending
offsets. This is a complete source-bound path review, not a theorem-prover
certificate or a claim of observed nonzero-pending relocation. No private
production state is changed to manufacture an unreachable case.

## Three actual allocation refusals

Each case uses a fresh owned worker process. It temporarily lowers only its
own RLIMIT_AS to its observed virtual size plus 64 KiB, then restores its
original limits. Raw prlimit64 and allocation traces bind each real failure.
The three targets are heap mremap growth, output mremap growth, and publication
malloc after the actual coordinator returns a publishable candidate.
The result case applies its documented allocator fixture only within that
worker; production allocator policy is not edited.

All three actual failures emit driver status 103 with no successful output
pointer or size. The poisoned owner is permanently invalidated; two later
actual query/close calls return 104 without another wrapped native call.
Five entire private regions are read and confirmed zero, the real provider
reset is checked for its actual stage, and destruction releases both row
mappings. The heap case resets two live SQL resources. Output/result cases
have already completed SQL and report zero, which is not a late-SQLite
failure claim. Complete target arguments, failed return/errno, limit restore,
owned process cleanup, per-stage results, zero observations and destructor
kernel events remain in the raw records.

The actual failure mechanisms do not inject a syscall return, fabricate NULL
or errno, alter SQL/provider replies, or accept a caller-supplied success.
The [runtime observation](runtime-observation.json) reports actual local
GNU glibc 2.43. Matching before/after version strings are not presented as a
libc binary-integrity fence or as Ubuntu-hosted qualification.

## Failure propagation and retained earlier evidence

Four negative tests actually execute each prerequisite and then explicitly
deny the next qualifier entry: held-WAL, full stream, arena, and allocation.
All four produce overall FAIL, keep previously executed successes accurately,
and leave later controls NOT_EXECUTED. These tests exercise failure propagation;
their explicit denials are not labeled as physical allocation failures.

The [first probe](first-probe-summary.json) rejected an attempted provider reuse
from another worktree because its canonical source namespace did not match.
That failure is preserved; the subsequent probe rebuilt the real provider in
this worktree and passed. The source-capture regression first exposed two
uncaptured filenames, together with an initial test assumption that source-map
values were records instead of SHA strings. Both original failures are retained.
The corrected regression verified the two omissions, then confirmed canonical
arena/abi.json and arena/exports.map names enter the unchanged collector.
See [the test-shape correction](sourcecapture-repair.json) and
[the canonical rename](sourcecapture-rename.json).

The earlier separate arena/resource probes and first complete ten-method run
retain their original source identities. They are not relabeled as the final
plan-pinned execution. [The first complete execution](initial-execution-summary.json)
passed in 410.525561628 seconds. All final code is identified by
[candidate-sources.json](candidate-sources.json); all original strict requirement
texts are byte-for-byte unchanged in parsed content.

## Evidence and remaining controls

The [raw evidence archive](raw-evidence.tar.xz) contains the earlier and final complete executions,
source versions, original/native artifacts, provider captures, actual kernel
traces, failed-source/test records, negative controls and exact producer scripts.
Only Cargo target and Python cache subtrees are explicitly excluded.
Each stored payload is decoded and hashed; internal links refer only to earlier
verified payloads and match each logical path's independent original identity.
Full xz integrity and complete forward readback are mandatory archive gates.

The positive schema is trnm.snapshot-private-custody-qualification.v4 with
SCOPED_CONTROLS_PASS for the five actual controls. Its scoped physical status
is SCOPED_SNAPSHOT_ARENA_AND_ALLOCATION_PASS. Strict Snapshot remains FAIL for:

- late-sqlite-failure
- guarded-carrier-lifetimes
- negative-source-integrity

All full-Snapshot, full-physical, Node and Rust-retirement flags remain false.
RowStream physical proof is retained for that owner and is never substituted
for Snapshot-specific behavior. All 37 mandatory partitions, original Rust tree
and Cargo.lock, 537 kernels / 170 foundations / 946 HIA files, 26 retained original
packages, zero retirement and all nine OPEN whole-project gates are unchanged.
