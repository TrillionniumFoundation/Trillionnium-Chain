# Complete native Ack append in the ordinary Worker

## Actual operation and retained original

The real [flush consumer](../../../trillionnium/crates/trnm-worker-agent/src/flush_submission.rs)
selects native Ack append with the existing `worker-task-state-candidate` feature
and `TRNM_WORKER_ACK_APPEND_PROFILE=selfhost`. It can independently select native
TaskLock using `worker-task-lock-candidate` and
`TRNM_WORKER_TASK_LOCK_PROFILE=selfhost`. Unsupported profiles, an absent feature
and changed source inputs fail closed. Native errors never retry the journal
operation through the original Rust implementation.

The original `main.rs`, `worker_journal.rs`, Cargo manifests, Cargo.lock and full
flush business body remain unchanged. The qualification harness restores only
the two explicit import selections before comparing with the original tree
`906e6320803fc3218f0f3b87de4d1c714873b2c4`. The restored flush is 23,980 bytes,
SHA-256 `c5e7051f654e5b838c41302c17fbaf56df69602d6dd6cf1d8b865f6daffd5884`.
The original test roster is retained and executed without ignoring failures.

## Native borrowed entry and static product

The added `trnm_worker_journal_append_ack_borrowed_v1` entry accepts a stack
descriptor containing 18 words and borrowed immutable UTF-8 fields. It validates
the descriptor and output separation before any clock or output effect. For an
admitted descriptor it obtains the real clock before summing field lengths,
allocating the private request arena or copying fields. Genuine HIA performs
the complete Ack JSON encoding and the retained complete append transaction.
Optional absence and present-but-empty fields remain distinct.

The previous v1 entry's first 679 instruction bytes remain exact, SHA-256
`d7fad3a83fa9c8f761a9e0b26acc2ab984f75c527145ac7f2e0d7fea8e2423e0`.
The deterministic static archive contains six objects and 294,282 bytes,
SHA-256 `9697a14c13884190ad6d10b786eacfeb581d9248bc042f28db16f89ba743dc08`.
Its 138-input source manifest is
`027e723878c5f4bfa79ef6d76b0f3ffae4148ce903ac77e4efd6b689b39ae513`.
All 23 actual relocations and every object text byte are read back from the
linked consumers. The embedded reader has one cache, 49,152 RX bytes followed
by 4,096 RW bytes; final ELF checks enforce the layout, NX stack, RELRO and no
writable executable segment. The only external runtime imports are
`clock_gettime` and `__errno_location`.

The compiler remains the genuine native compiler from Hepta
`f33d8da316de8fdf27b504371f1a5310997ff548`, SHA-256
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.
This observation does not claim a new complete compiler cold-start campaign.
TaskLock's existing 109-input manifest and native archive remain unchanged.

## Typed Rust errors and clock ordering

The bridge reconstructs the actual public error types: standard I/O, rustix,
UTF-8 and Serde JSON. The original error classifier and original journal
implementation are unchanged. Serde's private syntax/EOF constructors are
reached through fixed invalid diagnostic fragments and a constant-space
position prefix. No original journal replay or data-dependent hosted parser
substitutes for the native operation. Ack admits the 19 reachable retained
history reasons; four other Serde reasons remain explicitly refused.

Clock failure returns across the native ABI before the Rust wrapper panics.
Tests compare the actual `String` panic payload and verify outer-lock cleanup.
They do not establish identical panic source locations or allocator-failure
semantics. Diagnostic construction has linear position cost, including the
actual near-64-MiB position observation; it is not a constant-time claim.

Final review found that constructing a NUL-path error with `io::Error::new`
matched its text and kind but changed its public Debug and inner-error behavior.
Both Ack and TaskLock now obtain the actual standard constant error through
`std::fs::metadata("\0")`. The preserved Rust 1.95 `small_c_string.rs` source
shows that this fixed one-byte input fails C-string conversion before the
filesystem closure; the real journal path never enters this diagnostic.
Two actual original/native regressions compare Display, Debug, kind,
raw OS error, `get_ref`, `get_mut`, `source` and `into_inner`, and pass.
The final combined profile also passes changed-package, all-target strict
Clippy. The complete native Ack text and all 23 relocations remain verified.
The final Worker roster therefore adds nine Ack tests; TaskLock still adds five.

## Executed observations and failures

| Observation | Actual result |
| --- | --- |
| C11/C++17, O0/O2, retained v1 entry | Four consumers passed |
| C11/C++17, O0/O2, borrowed entry | Four consumers passed; 664 business calls |
| Descriptor and alias refusal controls | 424 refusals across ordinary and clock fixtures; no clock for rejected frames |
| Clock-before-allocation controls | Eight passed; real private allocation failures and exact clock/error ordering |
| Complete retained original Ack suite | 7/7 passed, 101.418 seconds |
| Complete typed Rust comparisons | 42 pairs / 161 requests passed with complete before/after comparisons |
| Rust bridge error and unwind tests | Ten passed in the complete bridge observation |
| Four actual Worker profiles | Default, feature-unselected, Ack and Ack+TaskLock builds and ELF checks completed |
| Default original Worker units | 347 passed, 36 failed, zero ignored or filtered |
| Explicit Ack Worker units | 352 passed, 39 failed, zero ignored or filtered |
| Explicit Ack+TaskLock Worker units | 357 passed, the same 39 failures, zero ignored or filtered |
| Flush integration, each executed profile | Four passed, one retained failure |
| Private stdio integration, each executed profile | 5/5 passed |
| Whole-Worker selection/source controls | Six controls refused the invalid selections or source bytes |
| Source-integrity negative suite | 43 passed |
| Migration inventory negative suite | Nine passed; all global gates remain open |
| Embedded inventory discovery | rg and Git discovery produce identical 1,943-item inventory; no prior item removed |
| Source-pack path and identity controls | Two positive controls and 29 actual refusals passed |
| Actual independent embedded source-pack build | Passed: 1,943 files / 35,720,618 bytes, no Git metadata, both native owners inspected in final Worker |

The complete four-profile local Worker run is **FAIL**, not partial acceptance:
42 commands completed in 289.397 seconds with unchanged source inputs. The 36
original failures also occur in the default Rust profile. The three added Ack
flush tests stop in the original child cleanup path before reaching Ack append;
the current executor's own `/proc/self/task/<own tid>/children` returns ENOENT.
The original cleanup deadline and its refusal remain intact. The sole flush
integration failure is
`real_reveal_timeout_stops_without_retry_or_acknowledgement`.
No failed test, missing interface or unexecuted profile is counted as passing.

This full local Worker observation precedes the final public NUL-error
compatibility correction. Its exact source identities are retained. Fresh
targeted diagnostics, independent source-pack construction and complete
committed-source runs are recorded separately in the accompanying receipt.

The initial Rust observer compilation failed with E0425 because the projected
test context omitted the original `try_lock_path` helper. The correction copies
the exact original helper into that test context; the original implementation
and classifier were not modified. The first whole-Worker attempt also correctly
refused an inherited internal `RUSTC` override. The harness now gives the
original observer the caller's unchanged environment and confines its selected
compiler override to its own Worker build. A second interrupted attempt ended
before the Worker profiles under disk pressure; incomplete output is retained
and is not classified as a complete pass or a semantic failure.

## Independent source-pack and parent validation

[The source-pack gate](../../tests/check_worker_ack_source_pack.py) compiles the
actual generated `include_bytes!` inventory, extracts every file into a fresh
directory without `.git`, verifies the complete file and directory roster,
and builds both selected native owners from that source tree. It checks the
final Worker using the exact two archives carried inside the pack. The
original six static inputs, all 109 TaskLock inputs, all 138 Ack inputs and both
sets of four native binding files remain included. It is a required call after
the original Worker CLI consumers; the original 37 groups and general
1200-second Worker limit are unchanged.

The completed pack observation passed with every extracted source byte unchanged.
The final Worker is 5,814,576 bytes, SHA-256
`2aeae59a945878d860eb96b58658d95504c564f7bbcc1739fc7f16a059879b27`.
It contains both inspected native owners. This gate builds and inspects the
real source pack; it does not claim execution of the full original Worker tests.

The separate [parent full-source proof](parent-full-validation.tar.xz) applies
to published parent `aec3844180628fbb0ef7642c4ca81df760658207`, tree
`fd1ee51459123bcb9541cada1a1413dc9af774d8` only. It contains 91 raw records plus
the checked manifest. Its full independent checkout verified all 47,525 tracked
items / 7,761,531,785 bytes. Repository checks covered 10,530 local links,
1,632 Rust files and 28 workspace packages. Original source integrity,
preflight, inventory and migration checks passed; PQ remains `HOLD_NO_GO`.

The parent's exact locked dependency graphs contain 185 default and 190
all-feature packages. Workspace formatting and the original full-workspace,
all-target, all-feature strict Clippy command passed. The first new Clippy
attempt failed because its temporary directory exceeded quota. Retrying the
same command with a task-owned `TMPDIR` passed in 77.695 seconds. The earlier
container SIGKILL failures and the quota failure remain preserved. These
parent results do not certify the new Ack commit or its runtime tests.

The [local receipt](local-observations.json) identifies actual result hashes,
source intervals and later execution outcomes. The [command archive](local-observations.tar.xz)
contains selected complete raw command streams and metadata, not
every large filesystem fixture or every executable. No archive or manifest
alone substitutes for an actual successful command.

## Remaining product gates

Native Event/Progress consumers and their single shared journal owner are next.
Private manual/automatic submission must preserve one mutex and cache across
all entry points. Complete Worker and Node behavior, allocator/unwind failures,
other targets, service budgets, model and consensus research, activation and
Rust package retirement remain independent requirements. Inventory remains
558 kernels, 186 foundations, 988 HIA sources, 26 retained original Rust packages,
zero retirements and nine open global gates. No whole native Worker, whole
native chain or production qualification is claimed.
