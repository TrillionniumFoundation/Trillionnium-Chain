# Native Worker child snapshot

This component executes the complete retained `descendant_owner::child_ids`
operation from
[command_runtime_exec.rs](../../../trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs).
The static Linux x86-64 owner opens its actual task directory, reads actual
directory entries and each task's `children` file, and returns the sorted,
deduplicated union together with the original `changed_tasks` rescan signal.
Its ordinary runtime uses syscalls and compiled HIA kernels, with no dynamic
loader, libc, Rust, Python, supplied PID, path, FD, task list, or proc bytes.

The operation accepts an absolute deadline. It does not establish authority to
signal or reap the returned processes. Installation, adopted-child identity
checks, PID reuse protection, pidfd lifecycle, complete cleanup retries,
command execution and Worker CLI integration have separate owners. This
component does not retire Rust or activate a production path.

## Actual scan and original error order

The persistent `worker-child-snapshot.elf` process requires only `argv[0]`.
Each nine-byte stdin packet contains command byte `1` followed by an absolute
`CLOCK_MONOTONIC` deadline in little-endian nanoseconds. Every call performs a
new complete scan; repeated calls retain private allocation capacity, not a
previous child set. EOF between packets ends the process normally.

1. Open the actual `/proc/self/task` directory with the retained Linux
   `opendir` flags and perform the real `fstat` directory check.
2. Read real `getdents64` records, ignoring inode-zero and dot entries as the
   original directory iterator does. Validate record bounds before reading
   names. A 32,768-byte directory buffer is refilled until actual EOF.
3. After the iterator yields a task or iteration error, check the actual
   monotonic clock against the unchanged deadline. This preserves the original
   loop's deadline check before `task?`. An expired deadline therefore wins
   over a yielded iteration error. An empty iterator has no loop-body deadline
   check. Actual `getdents64=ENOENT` has the retained libc EOF behavior.
4. Execute the compiled [task-name kernel](task_name.hepta) on the actual name:
   whole-name UTF-8 validation, then the original unsigned `u32` shape check.
   Build the child path from that same raw directory name, without replacing
   it with a reformatted number.
5. Open and read the actual task's `children` file through its held descriptor.
   Read at most 1,048,577 bytes and enforce the original 1,048,576-byte accepted
   bound. Only actual open/read `ENOENT` marks `changed_tasks=true` and continues
   the scan. `ESRCH`, permissions, and other errors remain errors.
6. Close the File at the original boundary, then run the compiled
   [children kernel](../../src/worker_agent/PROC_CHILDREN.md) over those exact
   bytes. It preserves whole-file UTF-8, whitespace, integer-error precedence,
   sorting and deduplication. Merge each successful set into the complete union.
7. Drop the actual directory stream and publish a complete result. Any semantic
   error discards the partial set and rescan flag before publication.

Open/read retries of `EINTR` occur at the original File boundaries. Directory
open, directory construction and directory iteration do not gain new retries.
There is no deadline extension between tasks or scans. The operation checks the
deadline at the original loop boundary; it does not claim a hard interruption
of a blocking kernel call or add a new mid-file deadline check.

### Real descriptor destruction

The qualification profile uses the retained Rust 1.95 debug File destructor,
which performs `fcntl(F_GETFD)` before close. Only `EBADF` aborts; other errno
values are ignored without retry. The native File path follows that behavior,
including an abort taking precedence over a preceding read failure. It resets
and unblocks `SIGABRT` and signals only its actual self PID and thread. The
precompiled DirStream path does not execute this extra File check.

| Boundary | Result |
| --- | --- |
| Successfully constructed directory, close returns 0 or `EINTR` | Preserve the completed scan outcome |
| Successfully constructed directory, close returns another errno | Fatal exit 101, no result for that call |
| Failed directory construction, cleanup close succeeds | Preserve the construction errno |
| Failed directory construction, cleanup close fails | Use the exact selected libc construction profile; retain the actual close return separately |
| Children File `F_GETFD=EBADF` | Self `SIGABRT`, no result for that call |
| Children File close fails | Preserve the read/parse outcome, matching ordinary File drop |

Close is never retried. A seccomp rule that denies close may keep the descriptor
open until process exit. Evidence records this condition explicitly; it is not
counted as successful closure. Ordinary returned calls independently check that
no task-directory or children-file descriptor remains open.

Failed construction is libc-sensitive. The reviewed `cleanup-errno` image
returns detail 5 when directory stat returns `EACCES` and cleanup returns `EIO`;
the reviewed `construction-errno` image returns detail 13 for the same calls.
Both preserve `directory_close_return=-5`. These are separate fixed products,
selected before execution from the actual loaded libc's exact SHA-256, with
unknown identities refused. See the shared [libc profile contract](../worker_subreaper_install/README.md#directory-construction-libc-profiles).
Qualification compares one exact expected detail for that selected profile; it
never accepts a set of alternative results. The old failure streams remain
separate evidence. The normal native program has no profile-selection command.

## Native state and publication

The full [ABI](abi.json) specifies the new private `WCHD0001` observation
namespace. This does not replace an existing network or stored format.

| Header bytes | Contents |
| --- | --- |
| 0–7 | `WCHD0001` |
| 8–31 | Command, outcome, stage, detail, changed flag, reserved zero: six `u32` values |
| 32–63 | Child count, request ordinal, input deadline, last observed monotonic clock: four `u64` values |
| 64–95 | Yielded task count, missing-file count, positive file-read bytes, directory-read calls: four `u64` values |
| 96–111 | Signed directory-close return and successful children-file open count |
| After byte 111 | `child_count` strictly increasing little-endian `u32` child IDs |

Outcome 0 is success. Outcomes 1–9 preserve IO errno, deadline, task-name
context/shape, children UTF-8, the three unsigned integer error classes, and the
original size limit. Error results contain no child IDs and clear
`changed_tasks`; observation counters still describe operations actually
performed. `changed_tasks=true` is a successful partial-task observation that
requires a later complete scan before the outer cleanup owner may claim
closure. A later scan starts fresh and can clear it.

One private 3,215,360-byte base mapping holds the directory buffer, path,
bounded file bytes and two 1 MiB HIA parser buffers. Two additional private
mappings hold the sorted union and next merge. Their capacities start at one
page and grow as needed, with overflow checks; the aggregate set is not given
the per-file 1 MiB cap. Equal IDs from two task files are emitted once. The
normal process reuses the mappings across calls; process exit ends their
lifetime. Mapping or internal ABI failures are fatal, never an empty success.

Exit 0 means clean EOF, including after returned semantic errors. Invalid
packets or arguments exit 64. Setup, allocation, internal ABI or delivery
failures exit 71. Directory destructor failure exits 101. File IO-safety failure
ends with `SIGABRT`, or fatal exit 134 if actual self signal delivery is denied.
Fatal calls publish no record; earlier complete records remain published.
Transport failure can leave an incomplete final frame, which the caller must
reject. Diagnostic stderr wording is not a protocol-equivalence claim.

## One scan body, with an explicit qualification caller

The ordinary ELF is executed independently for its protocol, persistent calls,
deadline/error precedence, actual FD cleanup and fatal termination. Real
multithreaded child-set equality is additionally checked through a private
qualification ABI in the **same image**. There is no alternate scanner and no
patched image. [contract.py](contract.py) fixes these offsets:

| Image offset | Operation |
| --- | --- |
| 351 | The unique scan body called by both entries |
| 2188 | The unique result builder used by both entries |
| 2491 | Private borrowed scan entry |
| 2572 | Private borrowed result release |
| 8192 | Actual compiled HIA task-name kernel |
| 73728 | Actual compiled HIA children kernel |

The borrowed scan takes only `rdi=absolute_deadline_ns`, allocates its own
private state, and returns its owned handle in `rax`. It preserves the System V
callee-saved registers and stack balance. The unique scan frame aligns each
actual HIA call. Its input does not contain a PID, name, path, descriptor, child
list, proc bytes, or claimed syscall result.

The returned state holds a completed record and its actual sorted-set mapping.
The private release entry takes that exact live handle once and performs the
actual `munmap` operations. This is an unsafe qualification FFI with explicit
ownership requirements; arbitrary pointers, stale handles and double release
are not a public API. The ordinary stdin protocol cannot invoke either private
entry. Holding two results at once demonstrates distinct real base/set/merge
mappings; reverse-order release is checked by both actual `mincore=ENOMEM` and
independent `/proc/<owner>/maps` observations.

The [Rust qualification caller](rust_reference.rs) creates real pipe-held
children and ordinary threads, invokes the complete unchanged original
`child_ids`, and calls the actual native scan in the same process. This gives
both operations the same actual PID set. It does not read directories for the
native code, pass PID lists, forge returned syscall data, or free native result
state on its behalf. This Rust caller is qualification infrastructure, not the
ordinary native runtime. Simultaneous borrowed calls and a production foreign
caller interface are not certified by the sequential lifetime test.

For the actual disappearance test, a parent observes its own child process with
ptrace. After the kernel has returned a real `getdents64` buffer containing a
fixture thread, the parent writes that thread's owned control pipe, observes
that the task really disappeared, and resumes the process. It changes no
register, memory, or syscall result. Separate original and native windows in
one process preserve the same held child PID set. Both scans return the same
children and `changed_tasks=true`; a later complete scan clears the flag.

## Construction and independent evidence

[emitter.hepta](emitter.hepta), compiled and executed through the pinned HIA
self-hosted backend, emits the complete static image. The hosted
[build.py](build.py) independently assembles
[adapter_linux_x64.S](adapter_linux_x64.S), rejects unresolved relocations,
checks every syscall/call destination and the private entry symbol addresses,
and compares the complete emitted image bytes. Both HIA kernel texts are
checked for absence of syscalls and copied unchanged at their fixed offsets.
[authoring/generate_emitter.py](authoring/generate_emitter.py) reproduces the
emitter source; it is not a runtime fallback.

Both reviewed images are 127,896 bytes:

| Libc construction profile | SHA-256 |
| --- | --- |
| `cleanup-errno` | `2b7520867358b4612247ae429d47b736c390b768e65902b21eaefa519629dc52` |
| `construction-errno` | `a5904638daba89022fc3eaaec0483f657abd82f225c58566d2addfe101fc2250` |

The cleanup profile remains byte-identical to the original qualified image.
The second image replaces only 15 bytes at adapter offsets `0x56c..0x57a` with
NOPs; every call, syscall, borrowed entry and HIA kernel offset stays fixed.
The HIA emitter constructs both exact variants, each checked against independent
assembly and its own immutable image pin. A prepared image is accepted only
when its pinned profile and recorded libc identity match the current host.
It has an RX load segment, RW non-executable stack and no dynamic interpreter.
Nine malformed emitter envelopes, unsupported modes and short output buffers
are rejected without changing either caller buffer. Transferred build evidence
must match the reviewed image, every private call address, and the complete
source-input set. Changing an image and its self-reported hash together does
not authorize a different image.

[original.py](original.py) checks the full retained source hash and extracts the
complete unchanged `child_ids`, `read_bounded` and original size constant.
It compiles that function using the retained Rust 1.95 compiler and exact locked
anyhow/rustix dependency graph. The isolated Cargo mode is `--offline --locked`;
the previously qualified exact captured dependency closure is also accepted
through `HIA_WORKER_INSTALL_DEPS`. Neither mode substitutes a rewritten model
or an IO shim. The embedded native image is checked again before compilation.

Rust's `Instant` representation remains private. The caller constructs it with
public operations from an actual monotonic-clock sample and records the
conservative conversion window. Comparisons use already-expired or ample-margin
deadlines, not an unproved nanosecond-edge conversion equivalence. The native
input deadline itself remains unchanged in the resulting record.

The full [qualification](qualify.py) contains 37 observation groups and 16
normal-protocol controls. It includes 16 persistent normal calls; real seccomp
open/read/iteration/close/F_GETFD failures; expired-deadline error precedence;
six fatal histories with original-matching exit or signal; and two late fatal
histories preserving four complete prefix frames and no output for the fatal
call. Same-process comparisons include six actual children across four tasks,
19 stable/live-unreaped/reaped/rescanned observations, two independent owned
results, and two real task-disappearance windows. Raw stdin/stdout/stderr,
exit codes, actual FDs/maps, kernel directory bytes and all original/native
build inputs are retained. Every response has one five-second external wall
limit spanning its header and tail; this does not extend the operation's
absolute deadline.

Full live qualification requires actual proc `children` files and permission to
observe the fixture's own child with ptrace. An environment that omits the proc
files correctly yields `changed_tasks=true`, but is refused for the complete
qualification; absence is not relabeled as an empty complete scan. The actual
directory tests do not manufacture malformed kernel dirents or million-byte
live proc child lists. Full-bound value parsing has its own independent
[original-loop qualification](../../src/worker_agent/PROC_CHILDREN.md).
Arbitrary filesystem corruption, allocation exhaustion, blocked self-signal
delivery, and nanosecond-boundary deadline equality are not claimed as covered
live comparisons.

## Reproduce

From the repository root with the pinned HIA/Rust environment and cached locked
Cargo dependencies, or the exact captured dependency closure:

```sh
bash scripts/project-preflight.sh
python3 -m hia.platform.worker_child_snapshot.authoring.generate_emitter --check
python3 -m hia.platform.worker_child_snapshot.qualify --output /absolute/new/output
python3 -m unittest hia.tests.test_worker_child_snapshot -v
```

All output directories must be fresh and outside `hia/`. To qualify the exact
native build on another Linux host, transfer the complete source closure and
build directory, then use `--prepared /absolute/transferred/build`. This mode
still compiles and executes the complete original on the qualification host;
it does not require a second HIA toolchain or bypass source/image checks.

For the dedicated unittest, set `HIA_WORKER_CHILD_SNAPSHOT_PREPARED` to that
build directory when needed. Set `HIA_WORKER_CHILD_SNAPSHOT_EVIDENCE` to a fresh
absolute evidence root. Without the latter, the test prints and retains a new
temporary directory. Success and failure both preserve complete raw evidence.
Source hashes are checked before and after qualification, including the
original source, lockfile, inherited dependency helpers, ABI, README and test
wrapper. Dedicated negative tests reject changed original/adapter sources,
mutated images with forged self-reported hashes, altered call addresses and
omitted build inputs.
