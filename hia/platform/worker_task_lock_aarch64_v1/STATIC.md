# AArch64 static TaskExecutionLock integration

This profile composes the qualified AArch64 File, JournalLock and
TaskExecutionLock foundations into an ordinary static archive. The path
decision body remains the genuine HIA source in
[task_lock_path.hepta](../../src/worker_agent/task_lock_path.hepta). The platform
object is an explicitly identified ISA boundary emitted by the existing HIA
object constructor.

## Source and link contract

[static_build.py](static_build.py) accepts the exact qualified platform object,
the exact direct HIA path object, its complete current and bounded receipts,
the unchanged Core and the qualified Journal image. It runs
ordinary relocatable composition, then makes the four private helper symbols
local before packaging one deterministic archive member. No compiler supplies
replacement TaskLock machine instructions.

[static_binding.py](static_binding.py) checks the complete input and merged
instruction extents, every local and global function, all 41 relocations,
all four helper binding changes, both embedded image sections and the shared
File cache address. Final executable inspection repeats complete relocation
and instruction binding, verifies RX/RW separation, a non-executable stack and
GNU RELRO, and rejects dynamic relocation of the TaskLock code or cache.

The original C11 and C++17 static client is compiled and executed at O0 and O2.
Its full contention, independent-task, retained-duplicate unlock, descriptor
closure, inode, byte-retention, repeated-owner and ABI-refusal checks are kept.
A successful packaging report is a prerequisite for materializing Cargo inputs.

## Ordinary Cargo selection

The existing feature is selected explicitly:

    export TRNM_WORKER_TASK_LOCK_PROFILE=aarch64-direct
    cargo test --offline --locked -p trnm-worker-agent --features worker-task-lock-candidate

The boundary and ordinary Worker each require native
aarch64-unknown-linux-gnu host and target. The boundary verifies its complete
source table, raw binding manifest, static archive and linker script before
staging. The ordinary Worker verifies the staged script against its source
bytes and applies the layout to the final executable. Merely enabling the
feature does not select an architecture-specific implementation. The existing
selfhost selector remains unchanged and is reached for its original profile.

The profile uses a 4096-byte Linux kernel page contract. Its explicit
[actual-slice entry](borrowed_extents.py) consumes each synchronous Rust slice's
pointer and actual extent. It rejects nonempty null, address wrap, overlapping
mutable ranges and extents beyond Rust's isize::MAX representation boundary
before touching caller memory. There is no fixed business-input capacity.
The caller must supply live allocations and valid exclusive mutable borrows;
this entry does not establish pointer provenance or allocation liveness.

[wide_path_binding.py](wide_path_binding.py) fixes the complete original bounded
receipt except its external output pathname, derives the entire current receipt,
and checks unchanged Core bytes, every nonentry function and all relocations.
The upstream bounded API is preserved as an independent comparison artifact.
The Cargo manifest and typed table explicitly bind this entry profile and the
absence of a fixed business-input capacity. Native wide-path comparisons and
all ordinary Worker suites remain separate actual qualification steps.
The original path corpus, filesystem cases, original Rust comparisons and
fork/descriptor lifecycle remain separately retained by the callable
TaskExecutionLock foundation. The static and Cargo reports identify the
additional behavior that was actually executed.

The original x86_64 archive, selector, source history and qualification inputs
remain separate. The complete ordinary Worker suites, strict Clippy, profile
refusals and final binary binding determine the integration result. This source
addition does not itself establish completion of the chain, service-budget
qualification, cross-target portability or legacy retirement.
