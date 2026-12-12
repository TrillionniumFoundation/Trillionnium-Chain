# Complete native TaskLock in the ordinary Worker

## Actual consumer

The real [flush consumer](../../../trillionnium/crates/trnm-worker-agent/src/flush_submission.rs)
selects the complete native owner only with `worker-task-lock-candidate` and
`TRNM_WORKER_TASK_LOCK_PROFILE=selfhost`. Its original function body and all
original tests are preserved. A unique private Rust guard holds the native
allocation for the complete operation; success, early errors and caller
unwinding release it once. Native failures never retry through the Rust owner.

The original `main.rs` SHA-256 remains
`479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d`;
`worker_journal.rs` remains
`7a9cb50d12fdfbffcf990cb8cbd896e4c1888d60226a64f9c0681bca47193d08`.
The consumer harness restores only the reviewed import splice and checks every
original Worker/Types source and test against the fixed original tree from
`906e6320803fc3218f0f3b87de4d1c714873b2c4`. The original Cargo.lock is unchanged.

## Genuine static product

[static_build.py](../../platform/worker_task_lock/static_build.py) packages the
two real HIA objects twice with deterministic GNU `ar`, reads all members back,
checks exact exports and closed imports, and executes C11/C++17 O0/O2 lifecycle
consumers. These cover contention, independent tasks, exact inode/file retention,
explicit unlock with duplicate descriptors, descriptor closure and repeated use.

The decoded archive is 51,506 bytes, SHA-256
`8a2e8a394f8a26fe9929775785bfe1be6382434aeaa879855a54f6275fe945ce`.
Its 109-input manifest binds genuine compiler
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`
from Hepta `f33d8da316de8fdf27b504371f1a5310997ff548`.
The build script validates sources, typed binding, manifest, archive and script
before staging exact outputs. Cargo metadata carries the script to the actual
Worker link. Final-ELF checks verify exact native/path instructions, 16,384-byte
RX and 4,096-byte RW sections, relative layout, one statx cache, RELRO and NX stack.

## Local observations and retained failures

| Observation | Actual result |
| --- | --- |
| Complete original TaskLock suite | 6/6 passed |
| Complete original Ack append | 7/7 passed, 109.726 seconds |
| Complete typed manual submission | 8/8 passed, 169.019 seconds; 234 pairs, four consumers, five mutex pairs |
| Ordinary static C11/C++17 consumers | Four variants passed |
| New actual Rust/native-flush tests | Five passed |
| Strict Clippy, changed packages with native profile | Passed |
| Workspace formatting | Passed |
| Source-integrity rejection controls | 43 passed |
| Complete automatic submission | Incomplete: original owned-child ptrace window refused with EPERM |
| Default original Worker units | 347 passed, 36 failed, zero ignored/filtered; original descendant cleanup failures |
| Explicit native Worker units | 352 passed, the same 36 failures; all five added tests passed |
| Both profiles' integration suites | Flush 4/5 with the same original cleanup failure; private stdio 5/5 |
| Selection/source refusal controls | Missing feature, unknown profile and changed source all refused |
| Actual embedded source pack | 1,843 files, 33,546,082 bytes; independent native Worker build and final ELF checks passed |
| Full-workspace/all-target/all-feature Clippy | Failed: original Node library process SIGKILL, also with one build job |

An initial extra build-dependency edge changed Cargo.lock and was correctly
refused by the original observers. That edge was removed and the exact lockfile
restored; typed generated constants now bind the archive without a new
dependency. The Ack rerun passed. The automatic observer subsequently reached
its real original inode window but the environment refused ptrace; no comparison
at that stopped phase is claimed. Default Worker failures occur without selecting
native TaskLock. Neither tests nor cleanup deadlines were changed.

The [ordinary consumer harness](../../tests/check_worker_task_lock_consumer.py)
records actual commands, raw streams, complete rosters, source identities and
binary identities across default, feature-only and explicit native profiles.
The distributed-source generator includes the exact reviewed 109-input closure
and all four native binding files, in addition to the existing inputs. A real
Rust `include_bytes` unpacker materialized the pack and built its explicit native
Worker without a Git checkout; source and final executable checks passed.
Its required CI call is appended to the existing original-Worker CLI job.
Failed or unexecuted checks never count as successful runs. Exact full-tree
repository/link checks use the separately materialized publication checkout;
the sparse local checkout does not substitute placeholders for historical files.

Selected exact command streams, source identities and failure observations are
retained in [the local command archive](local-observations.tar.xz), with its
[size and digest receipt](local-observations.json). This archive contains raw
records and metadata; it is not a complete filesystem-capacity or binary archive.

## Scope still open

This migrates one actual Worker lifetime. Allocator/cleanup-fault equivalence,
other Worker journal consumers, a whole native Worker, Node integration, other
targets, service budgets, model/consensus research, activation and Rust retirement
remain separate. Inventory remains 558 kernels, 186 foundations, 988 HIA sources,
26 retained original packages, zero retirements and nine open global gates.
The original 37 CI groups, 1200-second general Worker budget and all original
per-case limits are unchanged.
