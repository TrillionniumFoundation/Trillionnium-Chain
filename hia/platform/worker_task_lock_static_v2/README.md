# Composable complete TaskLock static owner

This additive packaging schema retains the complete existing TaskLock owner.
It adds no business kernel, foreign ABI, filesystem fallback or replacement
Rust owner. The frozen task path HIA, platform constructor, two object members,
three public v1 entries, safe Rust boundary, lock/File image and section script
remain byte-for-byte unchanged. The actual archive is the original 51,506-byte
archive.

## Callable packaging interface

The build module provides build(output), returning (archive_path, manifest),
sources(), returning the complete producer identity map, and
inspect_consumer(binary, directory, expected_needed=..., expected_runpaths=()).
The inspector reads the final executable and retained package without modifying
either.

The standard package layout is:

- owner.a, owner_sections.ld, static-owner.json and build.json.
- objects/adapter.o and objects/path-private.o.
- recovered/adapter.o and recovered/path-private.o.
- native/: the fresh unchanged static producer's outputs and ordinary clients.
- native/native/: original native construction, source capture and lock image.

The exact member order is adapter.o, then path-private.o. Manifest members
contain flat byte-count/SHA256 records. All three public names are preserved:

- trnm_worker_task_lock_acquire_v1
- trnm_worker_task_lock_release_v1
- trnm_worker_task_lock_snapshot_v1

The fourth complete global is wtl_path_hia. It resolves inside the archive.
There are no external native runtime imports, weak aliases or symbol renames.

The builder freshly executes the unchanged
[original static producer](../worker_task_lock/static_build.py), including its
ordinary C11/C++17 clients. Its manifest, typed binding, archive encoding and
linker script must match the frozen publication exactly. It then independently
packages and reads back both complete objects, verifies deterministic archive
identity and captures its full source interval.

## Source binding and ordinary Worker selection

The frozen original static manifest has 109 source inputs, including the raw
original Worker main.rs identity
479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d.
Its SHA256 is
ce77c4607a17e50a733c4f203206e6c38183abdd3aa335d5c706a9d7a4a21068.
This package preserves that binding and those source bytes.

A composed Worker uses a separate manifest binding every effective transformed
source. It must not select the old TaskLock profile against a changed main or
claim inverse-recovered bytes are its current physical source. The producer
still builds from the unchanged original TaskLock closure; the selected
consumer independently binds its reviewed transformation and final artifacts.

The existing safe boundary
[task_lock.rs](../../../trillionnium/crates/trnm-worker-task-state-boundary/src/task_lock.rs)
has SHA256
a656099ae97a6ca8d5b2ac4ef16b1aa4b9fd481a83b7efc2b3c728491bcd103f.
A composed library can include that module once and change the single library
import in the generated
[native_task_lock.rs](../../../trillionnium/crates/trnm-worker-agent/src/native_task_lock.rs).
Its actual binary and unit-test builds must emit worker_task_lock_hia.
The existing flush_submission.rs selection then calls the native adapter.

The original guard position remains after the dry-run skip and before the
post-lock Ack read. Its lifetime covers the complete submission processing
body, adapter subprocesses, appends and ingress save/CAS. Early error returns
drop it. No new process-wide mutex is held for the complete task lifetime.

The existing five adapter tests must remain in the selected Worker:
shared-inode contention, ordinary caller unwind, exact returned error classes,
the actual flush contention branch and the actual flush early-error release.
This component gate does not substitute for those complete Worker tests.

## File lifetime and storage placement

Acquire constructs the path with the unchanged genuine HIA function. The
retained journal lock image creates parent directories, admits the actual File,
acquires nonblocking flock and checks the named inode. Contention returns no
owner. Errors do not publish an owner. Completed directory creation can remain
after an error, as in the original.

The opaque Rust NonNull token is unique, non-cloneable and not exposed as a
descriptor. Drop calls its matching release entry once. Release first performs
the original explicit unlock, ignoring that result, then the exact File close
and owner unmap. Closing alone cannot release a lock when a duplicate or
inherited open file description remains live. Neither release nor acquire
unlinks or truncates a sidecar. Allocation/unmap-failure parity with Rust remains
outside the accepted ordinary-operation scope.

The immutable lock/File image occupies .wtl_lock_rx (16,384 bytes, RX) followed
immediately by .wtl_lock_rw (4,096 bytes, RW). Its one statx availability cache
is independent of the other Worker owners. The original File cache is a relaxed
availability byte. Every live TaskLock owns its own descriptor/allocation;
independent tasks need no lifetime-wide serialization.

The final inspector compares both complete instruction bodies (511 and 27,697
bytes), resolving every original relocation against the actual final addresses.
It checks the complete embedded image and initial cache bytes, file-backed
PT_LOAD bounds and offset congruence, exclusive owned extents, no dynamic native
symbol or native-storage relocation, non-executable stack, RELRO, eager binding,
and exact dynamic dependency/search-path rosters. The unchanged original
inspector also checks the same executable.

## Runnable qualification

Run the ordinary component gate with the pinned HIA compiler, Rust 1.95 and
locked offline dependency closure:

~~~sh
bash scripts/project-preflight.sh --audit
python3 -B -m unittest -v hia.tests.test_worker_task_lock_static_v2
~~~

HIA_WORKER_TASK_LOCK_STATIC_V2_EVIDENCE selects a fresh absolute evidence base.
The gate reruns the retained complete Rust/native TaskLock comparison unless
HIA_WORKER_TASK_LOCK_ORIGINAL_EVIDENCE identifies an already completed
worker_task_lock qualification directory. Reused evidence is reread by the
unchanged validator and its actual two native objects must match this capsule.

For an explicit five-owner composition, pass --peers a JSON object mapping
private, ingress, replace and flush to their actual accepted native directories,
each containing owner.a, its script, manifest, objects and recovered members:

~~~sh
python3 -B -m hia.platform.worker_task_lock_static_v2.qualify \
  --output /absolute/fresh/task-lock-static \
  --original-evidence /absolute/completed/task-lock/qualification \
  --peers /absolute/four-owner-directories.json
~~~

The same JSON path can be set in HIA_WORKER_TASK_LOCK_PEERS for the unittest.
With peers, the gate derives all counts from actual manifests, performs a real
whole-archive partial link and checks every strong global and unresolved
import. It then compiles four final C11/C++17 O0/O2 executables containing all
five owners, invokes all five final-ELF inspectors on each executable and runs
the original TaskLock client against those actual linked functions. The client
covers live contention, independent task IDs, explicit unlock with a live
duplicate, actual descriptor close, stable inode, retained bytes and 32 repeated
owners. The peer source and artifact interval must remain unchanged.

Without peers, the four executables qualify the complete TaskLock capsule;
four_owner_coexistence_qualified remains false. Ordinary Worker activation,
whole Worker completion, package retirement, resource-failure equivalence and
production activation are never granted by this component gate.
