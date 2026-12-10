# Snapshot-owned arena and allocation qualification

This qualification observes the actual Snapshot carrier and its native HIA
coordinator and row objects. It links the same three captured production objects
and the same provider into a separate observer library. The production library,
its four public entries, its HIA functions and original Rust references remain
unchanged. The observer library has its own identity and one qualification-only
callback setter.

## Transparent native boundary

[The assembly observer](../arena_observer.S) saves and restores all six original
argument registers, the original actual return bits, and the actual thread-local
errno. Its void callback receives argument values, never a writable saved return
frame. Calls to the real coordinator, provider, row entry, mremap, malloc and
provider_reset execute once with their original arguments. Without a callback,
each wrapper directly jumps to the corresponding real entry.

[The captured build](../build_arena_observer.py) verifies all actual production
artifacts, imports and exports, keeps object bytes unchanged, and binds every
observer source through the fresh production build. It retains the wrapper
disassembly, the actual compiler identity and both library identities.
The [ABI and reviewed growth invariant](abi.json) and
[qualification export map](exports.map) use filenames included by the unchanged
workflow source-capture rules. A regression test previously observed the two
omissions under their old names and now requires all observer inputs to be
present in that shared capture.

## Actual reachable mapping growth

[The arena worker](../arena_qualification.py) uses the unchanged original Rust
seed-stream/export/read-digest implementation and all six rows, including the
complete16MiB value. It compares exact metadata, complete native row payloads
and hashes, normal close, repeated close and an independently retained result.

At every real native grow dispatch, the observer captures the actual private
row-command bytes, the complete previous mapping, SQL state/work and every
retained owner record. It reserves one inaccessible adjacent page using actual
MAP_FIXED_NOREPLACE. It never replaces an existing mapping and releases only a
guard page it actually created. The original mremap receives unchanged arguments
and MREMAP_MAYMOVE; it must return a different real address.

The kernel trace must contain each exact mremap address/old extent/new extent/
result tuple. The complete old prefix and every owner field, including pending
row/context offsets and received bytes, must be preserved. SQL state/work must
remain identical. The next wrapped call must be the same captured row command
with only the grown pointer and capacity changed. Coordinator and provider
counts must not advance across this retry.

The original strict requirement remains verbatim:

> Observe actual row mapping relocation with retained pending offsets, preserved SQL continuation and no consumed SQL retry

The current carrier begins with output capacity4096 and only grows it. Its
generic row entry therefore cannot take the below4096 output-growth branch.
The Snapshot coordinator has one live builder; sr_start rejects an already
pending transfer and reserves the complete new transfer before installing its
pending fields. sr_chunk and sr_finish use the reserved row/context and do not
request mapping growth. Ordinary append/seal reject unfinished transfers;
public large-row retrieval requires the immutable owner after all transfers.

The runtime corpus actually observes nonzero pending fields during streaming.
At the reachable growth points those fields are zero and are checked unchanged.
This proves retention at those actual boundaries; it does not claim a dynamic
nonzero-pending relocation that the captured implementation prevents. The exact
81 coordinator functions,68 row functions,18 native source/include/carrier files
and ABI constants are bound to that reasoning. Changing a bound source or native
roster requires a reviewed new proof. This is source-bound reasoning combined
with actual kernel/native execution, not a theorem-prover certificate and not
a replacement for the runtime observations.

## Actual private allocation refusal

[The resource qualifier](../resource_qualification.py) runs heap, output and
result cases in three separate owned worker process groups. Each uses a real
maximum-value database created and exported by unchanged Rust. A worker lowers
only its own RLIMIT_AS to its observed virtual size plus64KiB around a targeted
real libc allocation, then restores the exact previous soft/hard limits before
collecting diagnostic output.

The heap/output cases target actual native dispatch2/3 growth of at least1MiB.
No syscall return is injected. A complete strace record must show the exact
mremap returning ENOMEM between the actual limit-set and limit-restore calls.
The original mapping remains valid and unchanged until the carrier's real abort
path erases it.

The result case observes the actual native publication descriptor and targets
only the corresponding independently owned malloc(length+8), after a real HIA
row result exists. Its isolated process sets the libc mmap threshold to64KiB
with an actual successful mallopt call and records malloc_trim's return. This
fixture changes no production allocator policy. The actual malloc must return
NULL/ENOMEM and the kernel trace must show a sufficiently large mapping request
failing ENOMEM inside the constrained interval. No pointer, errno or native
business reply is substituted.

Every case requires:

- Actual carrier103 and null/zero public result.
- The source-bound private dead flag equal to1 and cleared captured-input fields.
- Byte-observed erasure of the entire SQL state, SQL work, provider response,
  private heap and private output regions.
- Actual query and close calls returning104 without advancing any wrapped
  coordinator, provider, row, allocator or reset counter.
- The real provider-reset count: two held resources for the selected heap
  failure, and zero after already completed SQL for the output/result failures.
- Actual destruction and kernel-confirmed munmap of both private row mappings.
- Complete worker termination, absent owned process groups, empty stderr,
  unchanged source/artifact identities and restoration of the worker limits.

The void destructor is not a successful-close certificate. Its observed resource
release is kept distinct from native business close.

## Mandatory use and remaining scope

The canonical qualifier executes both controls unconditionally after custody,
held-WAL and the unchanged complete RowStream gate. Separate explicit negative
tests really run the preceding controls and then deny arena or allocation
execution. Earlier success must not admit a failed later control.

The final outer fence re-reads every actual physical-worker source and artifact,
including the original references, production objects, observer libraries,
provider, compiler and tracer. Source drift downgrades earlier successes.

These observations qualify only native-arena-relocation and
native-allocation-failure. The requirements for late SQLite failure, guarded
carrier lifetimes and negative source integrity remain open. In particular,
physical resource erasure here does not cover every guarded or interrupted
lifetime, and an allocation failure after successful SQL close does not test a
failing FINALIZE/COMMIT/CLOSE. RowStream's separate physical proof is not used as
Snapshot physical evidence. Full Snapshot/physical/Node qualification, source
finality,100M-row capacity and Rust retirement remain false.
