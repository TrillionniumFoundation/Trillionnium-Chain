# Callable shared Worker subreaper installation

This new owner is a prerequisite for composing concurrent native Worker command
runs. The existing native installation image is a sequential process protocol;
the retained Worker uses one process-wide `OnceLock` and permits concurrent
calls. This component gives that installation operation a shared native Once,
independent per-call scratch, and an owned callable result.

Qualification requires the complete original differential, deterministic
contention and retained readback gates described below. A build or smoke
observation alone does not satisfy that contract.
Full Worker spawn, command collection, signaling, final leader wait, Node/CLI
integration, portable targets and Rust retirement remain separate obligations.

## Actual shared state and kernel operations

One private RW page holds a single installation Once for this owner instance.
The pinned Rust 1.95 Once states are retained: incomplete 3, running 1, queued
bit 4, and complete 0. Atomic compare-exchange selects exactly one initializer.
The initializer obtains the actual PID and executes
`prctl(PR_SET_CHILD_SUBREAPER, getpid())`. Its success or errno is a completed
value. A failed syscall is permanently cached; it is not a poisoned or retryable
initialization.

The publication exchange releases the complete cached value before waiting
calls can observe completion. Contenders queue through actual
`FUTEX_WAIT_BITSET | FUTEX_PRIVATE_FLAG`; the initializer wakes queued calls
with `FUTEX_WAKE | FUTEX_PRIVATE_FLAG`. EINTR rechecks and retries the actual
futex wait. Other futex wait returns cause the same outer-state recheck as the
retained Rust implementation. The returned wake result is ignored as in Rust.
There is no timeout, reset, external claimed-state input, or fallback initializer.

Each call then invokes the complete frozen native installation operation with
its cached initial result and a separate anonymous scratch mapping. The property
recheck, actual self proc read/parser, task-directory construction, self pidfd,
wait capability probe, and original FD/drop error precedence remain its actual
syscall body. Calls are not serialized across those independent operations.

## Explicit derivation and memory permissions

The existing 29038-byte native installation image is rebuilt through its own
pinned HIA source and must have SHA256
`b72117071f5a05597513d54613654eb60bed3e1fca87659d3d7626b533f8593c`.
It is embedded at byte 4096. Exactly one byte of its former stdout publication
entry changes to RET. The new callable owner supplies the observation fields
after that return; no proc reader, parser, directory, pidfd or wait instruction
is changed. Existing installation source and artifacts remain unchanged.

The new ELF is 40960 bytes. Its first 36864 bytes are RX; the final page is RW.
Neither page range is writable and executable together, and the stack is RW.
One source-verified image instance is held for the lifetime of this native
owner. Its state is never reset or shared with another process by a shared file
mapping. Fork inherits the private Once state just as the original Rust static
does; it does not invent a new installation attempt in the child.

## Callable and ordinary routes

The unsafe private C ABI is defined in
[worker_subreaper_shared.h](worker_subreaper_shared.h). `install` returns an
exclusive native-owned result mapping, including on a semantic install failure.
`snapshot` copies its complete 128-byte observation, and `release` performs the
actual munmap. A refused munmap leaves the exclusive handle live. Allocation
failure reports its actual errno without publishing a result; allocator failure
parity with Rust is not claimed.

The new private `WSHC0001` namespace uses the existing installation observation
field positions. Bytes 120–127 additionally report the aggregate number of
actual Once futex waits issued when this result is observed. Request ordinals
are unique across concurrent calls. Those counters are observations and never
supply a process identity or kernel capability to an operation.

The normal ELF accepts byte 1 for each call, publishes a complete 128-byte
record, and releases that result before the next request. EOF exits zero;
invalid argc or a command other than 1 exits 64. Earlier complete records remain
published if a later command is invalid. It offers no property mutation,
qualification mode or external PID/path/fd input.

The initializer cannot unwind through this native ABI. The existing fatal
File/OwnedFd IO-safety behavior remains fatal. Caught Rust panic/unwind behavior,
out-of-memory parity and destruction while another call is active are outside
this unsafe private ABI; none is silently translated into successful install.

## Executable qualification contract

`python -m unittest hia.tests.test_worker_subreaper_shared -v` rebuilds the exact
HIA image and fresh original Rust executable and shared library. The complete
seven original declarations, including the unchanged static `OnceLock`, are
extracted from the pinned Worker source. Thread-local observers forward actual
syscalls and do not supply installation decisions.

Nine paired scenarios use 16 simultaneous initial callers. A controller holds
the actual first SET with kernel seccomp notification until an owned competitor
is observed sleeping in the actual Once futex. Successful controls continue the
original kernel operation; failed SET uses actual kernel errno 13. Later phases
exercise permanently cached failure, external property disable/recovery, fork
inheritance and per-thread GET, pidfd, wait and proc-open faults. The native
futex address must match its private RW page. Every live result retains its own
bytes through all other callers, and actual mincore/munmap observations verify
its release. Fork controls retain the actual child output and successful reap.

Fourteen normal executable runs cover both original and native EOF, repeated
requests, invalid commands, retained valid prefixes and invalid argument count.
Independent C11 and C++17 consumers use the published unsafe header and verify
two simultaneously live results plus their actual release. Eight HIA emitter
calls retain full input/output/canary bytes and exact atomic refusals. Two
additional actual HIA calls retain both complete libc profile compositions.

The proof reader requires the complete source closure, retained compiler and
Cargo execution streams, exact dependency graph, actual held native compiler
invocation, all named normal controls and every raw kernel/lifetime record.
Thirty-one resealed omission/forgery controls replay the reader, including
identically corrupted observations from both backends. A later readback repeats
those actual refusals instead of accepting their summary count.

The retained native assembler/inspection executables and linker bytes must match
their complete mandatory identity roster. Actual process and worker TIDs must be
positive, representable kernel IDs; agreement among forged zero-ID summaries is
not accepted as a kernel observation.

Set `HIA_WORKER_SUBREAPER_SHARED_EVIDENCE` to a fresh absolute parent directory.
The `qualification` child contains the complete positive proof; its sibling
`qualification-readback-mutants` retains the negative inputs. Qualification
watchdogs bound only owned test processes. They do not add a timeout or shortcut
to the native installation operation.

## Exact libc profile propagation

The shared Once adapter and HIA emitter remain byte-for-byte unchanged. Their
embedded complete installation image uses the exact profile selected by
`worker_subreaper_install/libc_profile.py`; unknown libc identities are refused.
Builds execute and retain both HIA compositions. The ordinary image alias and
all actual original/native comparisons use one current profile throughout.

| Profile | Complete 40,960-byte shared image SHA256 |
| --- | --- |
| `cleanup-errno` | `7ef4070718aa007b761d2fab5297c69fa7ff63b84513f5fe43a670f32b890b73` |
| `construction-errno` | `66468218d82f858a54bf44657a3c1a0b51cf64cd1ec348ddd9d5a734913344c3` |

Both compositions retain the same ELF layout, W^X split, callable offsets and
single publication-return derivation. Full readback verifies both fixed hashes,
their corresponding complete installation dependencies, and the actual HIA
input/output/tail records. Each concurrency fixture identifies its actual
loaded libc before and after the original or native operation. The profile
selector is part of both construction and qualification source captures.

Four added resealed controls reject a changed libc claim, a missing profile
image, omitted actual profile-emission receipts and a swapped ordinary alias.
Pure byte-admission controls also reject an image from the other named profile.
These checks do not execute a mismatched image or accept either of two errno
values in a comparison.
