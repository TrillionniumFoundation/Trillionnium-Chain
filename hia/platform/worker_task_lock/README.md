# Worker TaskExecutionLock owner

This finite Linux x86-64 component implements the active `task_lock_path`,
`try_acquire_task_lock` and `TaskExecutionLock::drop` boundary from
`trillionnium/crates/trnm-worker-agent/src/main.rs`. It compiles path/value
decisions as genuine HIA and composes the unchanged qualified journal lock
image for directory creation, file admission, nonblocking flock, named inode
checking, metadata observation and final close/unmap.

The public callable contract is in `worker_task_lock.h`. The shared object
exports acquire, snapshot and release functions. A successful acquire returns
a live opaque owner; caller-visible history or metadata cannot supply lock
authority. The loaded library must outlive every owner.

## Path and acquisition semantics

The genuine HIA source is `hia/src/worker_agent/task_lock_path.hepta`.
Its raw Unix parent handling preserves the difference between no parent and
an empty parent. Only no parent substitutes `.`. Trailing separators and
non-leading `.` components follow the retained Rust Path behavior; `..`
remains a component. Internal parent bytes are retained, including non-UTF-8.

Only the final filename is checked for UTF-8. Missing filenames and filenames
that are not UTF-8 substitute `trnm-worker-agent-acks.jsonl`. The resulting
name is `.<filename>.task-<unsigned decimal task ID>.lock`. Every u64 task ID,
including zero and 18446744073709551615, has its complete decimal spelling.
Valid filename NUL bytes remain bytes until the actual filesystem operation
rejects them; an invalid UTF-8 filename selects the original fallback first.

The native adapter constructs private HIA input/output buffers and invokes
that actual compiled function before calling the immutable journal lock
entry. The helper retains its original operation order and real error
results. Nonblocking contention returns no owner. Both output slots remain
unchanged on failure; the owner slot remains unchanged on normal contention.
Any completed parent directory creation survives a later failure, as in the
original. Neither acquisition nor release unlinks or truncates the sidecar.

## Explicit unlock and ownership

TaskExecutionLock adds exactly the original explicit `flock(LOCK_UN)` before
the file owner is released. The unlock result is ignored, without an EINTR
retry, matching the unchanged Drop body. The qualified file release then
performs its original debug pre-close guard, one close attempt and native
owner unmap. Its descriptor field at offset 16 is a private, source-bound
layout from the immutable file image; callers cannot provide a substitute fd.

The qualifier retains a duplicate descriptor while releasing the owner.
An independently opened contender must then acquire the same inode even
though the duplicated open file description remains live. This distinguishes
the explicit unlock behavior from close-only cleanup. Reacquisition preserves
the inode and any preexisting lock-file bytes. An owner cannot be reused after
successful release. Failed native unmap preserves the existing released-fd
retry boundary and does not repeat the unlock or close.

## Construction and qualification

`authoring/generate_path.py` generates genuine HIA decisions with exact pinned
UTF-8, u64 decimal and word-transport helper bodies. It is a development tool,
not a runtime proxy. `authoring/generate_emitter.py` generates the explicitly
declared platform ISA object constructor. Its literal bytes are platform
ownership code; they are not represented as genuine HIA business logic.

The builder executes the constructor with the pinned native HIA compiler,
freshly builds and binds the exact complete journal lock image, compiles the
path HIA separately and verifies its complete instruction text in the linked
product. It verifies the exact three exports, no runtime imports, separate RX
and RW segments, a non-executable stack, RELRO and one embedded file statx
cache. It captures sources before and after construction without relaxing
upstream component checks.

The full gate is:

```sh
python3 -B -m unittest -v hia.tests.test_worker_task_lock
```

It requires the pinned genuine HIA toolchain and the repository's exact Rust
toolchain/locked dependencies. `HIA_WORKER_TASK_LOCK_EVIDENCE` can select a
fresh absolute evidence base. The original oracle compiles the unchanged
task struct, Drop implementation, both task functions and all five complete
journal dependencies. The gate compares both Direct and Selfhost path values
with the complete original function, runs ordinary filesystem pairs, checks
four independent C11/C++17 optimizer consumers, and rereads retained evidence
with controls for omitted or correlated claims.

This source does not claim a whole Worker rewrite, package retirement,
allocator panic/unwind parity, fault-injection coverage or production
activation. The native representation bound `INT64_MAX - 128` reserves space
for private framing and allocation; it is not an additional operational
pathname limit. Actual filesystem pathname limits and errors remain visible.
