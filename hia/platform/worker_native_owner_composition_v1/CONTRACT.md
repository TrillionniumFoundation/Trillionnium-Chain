# Ordinary Worker native owner composition

This layer reuses the complete source-bound worker_subreaper_shared and
worker_descendant_reap native implementations. Their images are constructed by
the existing actual HIA emitters and include the existing HIA proc identity and
child-list parsers. The native control graph is retained machine instruction
source; this layer does not describe assembly literals as newly written HIA
business logic.

The only reaper graph derivation is lossless error transport. If the original
child snapshot reports outcome 5 (invalid UTF-8), its already-owned raw buffer
and exact length are copied into the returned reaper allocation before the
original snapshot release. Classification, retry policy, all system calls,
ownership checks, release order and the original 128-byte public observation
record remain unchanged. The two complete embedded reader/snapshot images
remain byte-identical. No proc path, FD, child list or read data is supplied by
the production caller.

The private copy entry takes two live buffers owned by the same invocation.
It copies at most 1048576 bytes from snapshot+65536 to reaper+4096 and records
the byte length at reaper+280. It is not a general public pointer API. Production
invokes it only after the original native parser rejected UTF-8. Constructing
std::str::Utf8Error from those exact retained bytes is Rust error marshalling,
without another filesystem observation or parser decision in the owner loop.

The shared image retains its single process-wide writable Once page. Code
pages are executable and read-only; that separate page is writable and never
executable. Per-call result allocations retain their original exclusive
ownership and exact release contract. Reaper image pages are executable and
read-only. These component artifacts do not qualify the entire Worker, do not
activate production or consensus, and do not retire any global gate.

research_targets=[]


## Ordinary Worker integration

The explicit worker-native-owner-candidate feature and
TRNM_WORKER_NATIVE_OWNER_PROFILE=selfhost select the real bounded collector's
shared installation and descendant cleanup calls. Unselected builds retain the
original Rust owner. The current native profile requires Linux x86-64 and debug
assertions: the retained image includes the reviewed File/OwnedFd debug close
guard. A release-profile selection is refused at compilation.

The archive stores two complete immutable HIA-emitted PIC images as read-only
object data. Assembly literals are not newly authored HIA business logic.
The Rust loader allocates private RW pages, copies verified source-bound image
bytes, then changes only code pages to RX. Shared Once data remains a separate
RW page. A process-lifetime OnceLock retains the mappings. The native image owns
the actual SET-once/cached-error behavior; no second Rust boolean cache does.

Rust transports the original public error types and context strings. The
derived reaper preserves exact failing UTF-8 bytes before its existing snapshot
release. No proc bytes, children list or ownership decision is supplied by Rust.
The reaper retains its original control flow and exact descriptor cleanup.

Deadline conversion uses public APIs: sample monotonic time, then Instant::now,
then add only the remaining duration. This cannot extend the caller's deadline,
but can conservatively shorten it by the sampling interval. The collector still
uses the unchanged original Instant for leader wait and final expiry. This
does not claim access to Instant's private representation.

The complete owner performs its own original self-pidfd capability probe.
Selection must not add a duplicate standalone pidfd probe. The direct pidfd
tests remain; its collector test verifies the complete native owner when that
owner is selected. Unit/ordinary object counts are reported separately if
linker garbage collection removes the unused standalone pidfd pair.

A rejected shared munmap is not retried and does not replace the operation's
error. The otherwise unreachable mapping stays with the process until exit.
Reap release retains its original fatal ABI guard. No live mapping, native Once,
held child, descriptor, or external worktree is reset.

The original 15 collector tests retain their names and bodies. Additional tests
exercise actual selected calls, owned-child faults, public error types,
concurrent initialization, expiry, and loaded-image W^X identity. No component
result retires whole-Worker or whole-chain qualification gates.


## Final source and retained diagnostics

The actual Rust boundary tests are compiled from
hia/tests/rust_worker_native_owner_composition.rs and are included by the
selected production bridge. The source-bound producer includes that exact
file and the additive migration registry. A new registry row owns only the
lossless reaper emitter; the original shared/reaper registration stays intact.

The first source diagnostic retains two test-harness corrections: Linux
PR_SET_NAME affected the libtest worker thread, whereas the owner reads the
thread-group leader's stat; the isolated test now writes only its own leader's
comm. Shared record byte offset 120 is the cumulative Once futex wait count,
not a waitid count. Concurrent calls after one completed install must preserve
that count and the single SET attempt. Neither correction changes native code,
process-observation order, ownership or cleanup.

The two Clippy findings are corrected without allowances: use the exact public
is_multiple_of predicate and return the existing converted deadline Result.
The original 150ms activation test and all original collector test bodies,
names and deadlines are unchanged. Its first timeout and one exact successful
replay remain separate evidence; no component test replaces the complete final
four-configuration run.
