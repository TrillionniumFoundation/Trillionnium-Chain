# Ordinary Worker private, ingress, CAS, flush and task-lock composition

This additive selection combines five separate native owners in the ordinary
Worker: private submission v6, ingress snapshot v3, replacement v2, pure
ingress flush update, and TaskExecutionLock. It retains the source, dependency,
runtime and failure controls of the
[private/read/CAS/flush composition](../worker_ingress_consumer_v3/README.md).
Earlier qualifiers and observations remain unchanged. Acceptance requires a
new complete run on this selection's actual reference and candidate commits.

## Task-lock lifetime and errors

The unchanged safe TaskLock boundary owns one opaque native allocation. The
selected adapter preserves the original error conversion and calls that
boundary directly. It does not reopen a failed task path or retry through the
Rust lock implementation. The only change to the original adapter is its
import from the same composed library that holds the other safe boundaries.

The real `process_submission_record` body retains its named `_task_lock`
guard. Acquisition remains after the dry-run branch and before the second
acknowledgement read. Ownership covers adapter subprocesses, acknowledgement
and progress writes, and any ingress snapshot update. Every early error return
and ordinary caller unwind drops the guard.

Release performs the original explicit unlock before closing the retained
file. A forked child can briefly inherit a CLOEXEC descriptor, so closing the
parent descriptor alone does not preserve the original lifetime. Sidecar
files remain on disk, retain their inode, and are neither unlinked nor
truncated. Independent owners remain independent; composition adds no mutex
held over the entire task-processing lifetime.

The static capsule preserves the original task-lock archive and all three
public operations: acquire, snapshot and release. Rust uses acquire and
release without exposing the descriptor or snapshot as a new ownership right.
Each final executable is checked for one complete TaskLock File image and
one associated statx cache.

## Explicit source and artifact selection

The new source, package and qualification namespaces are:

- `trnm.worker-private-ingress-replace-flush-lock-source.v4`
- `trnm.worker-private-ingress-replace-flush-lock-package.v4`
- `trnm.worker-private-ingress-replace-flush-lock-qualification.v4`

Only the separately materialized candidate selects this profile and feature:

```sh
TRNM_WORKER_COMPOSED_NATIVE_PROFILE=private-v6-ingress-v3-replace-v2-flush-v1-lock-v1 \
  cargo build --locked --offline --manifest-path trillionnium/Cargo.toml \
  -p trnm-worker-agent --features worker-composed-native-v4-candidate
```

The complete transform contains 15 effective source files and 12 artifacts:
a manifest, its binding, and five separate archive-hex/linker-script pairs.
The genuine selected commit changes exactly 27 paths: six original files are
modified and 21 files are added. The complete inverse recovers all six
original byte strings, including the original flush and task-lock adapters.

Original and effective hashes retain separate meanings. All effective files,
unchanged inputs and recovered originals must match their respective domains.
The original private admission and frozen binding remain unchanged. The
generated binding is covered by the real final Git/source qualification; it
does not claim to hash itself.

The derived `worker_journal_cas_v2.rs` continues to leave the original journal
file unchanged. The original encode/replace path is compiled for tests and
for the unselected Rust path through explicit configuration. No lint
allowance or suppressed warning is introduced.

## Complete native construction

Actual component manifests supply the member and global rosters. This version
requires 19 private, six ingress, four replacement, one flush and two task-lock
members: 32 objects and 79 globals. TaskLock contributes the three
`trnm_worker_task_lock_*_v1` public functions and `wtl_path_hia`, with no
runtime imports. The complete per-component rosters must be disjoint, and
their union must match the actual composition.

Every archive is linked whole and every exact linker script is applied.
All 79 native definitions are retained. Construction also performs the actual
frozen-Ack compatibility link. The five native inspectors examine the same
development Worker, test-profile Worker and Worker unit-test executable.
Their observations must refer to identical executable bytes, complete
relocated instruction bodies, required image permissions and permitted host
dependencies. Original Workers must contain none of these selected definitions.
Selected native DSOs and runtime search paths remain forbidden.

## Full qualification and retained tests

Run from an actual clean committed producer with the pinned HIA compiler,
Rust 1.95.0 and exact locked dependencies. Use fresh evidence and target paths:

```sh
bash scripts/project-preflight.sh
python -B -m unittest hia.tests.test_worker_ingress_consumer_v4 -v
python -B -m hia.platform.worker_ingress_consumer_v4.qualify \
  --output /absolute/fresh/worker-five-owner-evidence \
  --target-dir /absolute/fresh/worker-five-owner-target
```

| Actual source domain | Worker units | Bounded flush | Private stdio |
| --- | ---: | ---: | ---: |
| Original | 390 | 5 | 5 |
| Private, read, CAS, flush and task-lock candidate | 423 | 5 | 5 |

The 28 previous additions remain unchanged: eight private, six ingress-read,
eight CAS-save and six flush-update tests. Five existing task-lock adapter
tests become active under `flush_submission::native_task_lock::tests`.
They cover shared inode contention with the original owner, ordinary caller
unwind, original error classes, the actual flush contention branch and release
before returning an actual flush error. Their roster includes both
`actual_flush_*` tests; it is extracted from `#[test]` declarations.

The gate obtains and executes every test name without filtering. It requires
the exact 390-to-423 roster relation and both complete five-test integration
suites. Unit and integration deadlines remain 1,200 and 60 seconds. The ordinary
build, test build and strict Clippy deadlines remain 240 seconds; workspace
formatting remains 60 seconds. Equal failures, partial output, a timeout or a
failed phase cannot become acceptance.

Qualification also requires the locked 28-member Cargo graph, unchanged
registry and lockfile bytes, fresh ordinary and test builds, complete workspace
formatting, strict all-target Worker Clippy and unchanged producer, reference,
candidate and native artifact intervals. The 13 source/outcome controls exercise
selection, inverse recovery, complete rosters and refusal of incomplete or
failed observations. They do not replace native execution.

## Scope

This module defines an acceptance procedure. A PASS claim requires the
completed receipt for the same actual reference and candidate pair. It retires
no Rust package, does not establish a whole Worker or whole chain rewrite, and
does not activate production. Ordinary caller-unwind coverage does not establish
native allocation-failure, allocator panic or unmap/cleanup-fault parity.
The other unqualified boundaries of the retained owners remain explicit
limitations and are not changed by composition.
