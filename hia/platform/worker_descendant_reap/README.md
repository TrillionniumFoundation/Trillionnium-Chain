# Native Worker descendant reaper

This component implements the complete retained `descendant_owner::reap`,
`retry_malformed_proc_numbers` and `reap_one_complete_scan` operation in
[the original Worker](../../../trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs).
It obtains the actual owner PID, pins the leader identity, scans actual procfs
tasks and children, opens real pidfds only for owned members of the pinned group,
reaps those children, and repeats complete scans until the original completion
condition or unchanged deadline is reached.

The native image uses the existing HIA platform emission convention: the pinned
Selfhost compiler compiles [emitter.hepta](emitter.hepta), and that actual native
HIA program emits the complete fixed syscall owner. The ordinary runtime has no
Rust, Python, libc, dynamic loader or external process supplying its decisions.
The independent [assembly listing](adapter_linux_x64.S) is an authoring and
verification input; it is never selected as a runtime fallback. Native execution
is compared with the unchanged original operation, rather than a rewritten
reference implementation.

This closes a finite development boundary for the cleanup operation. Subreaper
installation, spawning an adapter, signaling its group, pipe collection, Worker
command integration, portable targets and whole-package retirement remain
separate obligations. No service is activated.

## Actual ownership and ordering

The sole operation input is a positive signed-range process-group leader PID and
an absolute `CLOCK_MONOTONIC` deadline. Neither the process protocol nor private
call accepts paths, descriptors, identities, child lists or claimed syscall data.

1. Read the initial leader's actual procfs identity before the original first
   deadline check. Require its PID and group to equal the requested leader and
   its parent to equal the actual current process. Hold the complete PID,
   parent, group and start-time identity for this scan attempt.
2. Check the deadline, reread the leader, require exact identity equality, and
   observe its exit through `waitid(P_PID, WEXITED | WNOHANG | WNOWAIT)`. The leader
   stays unreaped and pins the group while descendants are classified.
3. Invoke the complete existing [child snapshot owner](../worker_child_snapshot/README.md)
   through the identical immutable native image and its existing callable entry.
   A missing task file preserves `changed_tasks=true`; it cannot establish cleanup
   closure. Release each snapshot's actual mappings after its use.
4. Check the deadline before each yielded child. Skip the leader, missing
   identities and processes whose actual PID, parent or group does not match.
   A matching child makes the scan incomplete even if it disappears next.
5. Open a pidfd for that actual classified child. On actual `ESRCH`, reread procfs:
   only confirmed absence permits continuation into another complete scan.
   A still-present or recycled PID keeps the typed pidfd error. Other pidfd
   errors, including `EINTR`, remain errors at the original boundary.
6. With the descriptor held, reread and require the exact child identity. Then
   `waitid(P_PIDFD, WEXITED | WNOHANG)` may consume this child's exit. Child-wait
   `EINTR` preserves the original continue behavior. Close the descriptor once;
   the original debug File/OwnedFd safety check remains in effect.
7. Check the deadline again. Success requires an exited, still-pinned leader
   and a complete scan with no owned child or changed task. Otherwise perform
   the original one-millisecond-or-remaining-time sleep and scan again.

The outer retry restarts the complete operation only for original numeric proc
parse errors or a **std::io** `ESRCH`, while time remains. A **rustix** `ESRCH`
from pidfd or wait is not that retry signal. No retry extends the deadline.
Actual earlier reaps remain real effects if a later operation fails; the result
records them and does not invent rollback.

The adapter never uses `wait(-1)`, never reaps the leader, never waits on an
unclassified process and never sends a descendant signal. Its only signal path
is the existing debug IO-safety abort directed to its actual self PID/thread.
Blocking kernel operations and scheduler delays retain their original limits;
this is not an independent hard real-time cancellation guarantee.

## Frozen components and private result

The complete cleanup-errno profile image is **193,432 bytes**, SHA-256
`504dc756947c2d8f282864dd4bd9213dba6aa5fdb7d94f2a1d05462582d57045`.
The source-bound builder independently assembles the fixed listing, rejects
relocations, checks instruction bytes and exact callable offsets, and compares
the full HIA-emitted image with the independent construction.

The [original proc reader](../worker_proc_identity/README.md) is rebuilt from its
exact HIA input and retains its complete bounded read, parser, actual close and
error precedence. Two explicit fixed-byte derivations change its publication
boundary to return and route its File-close guard to this owner's identical
debug safety operation. All other reader bytes stay exact. The complete selected
127,896-byte child-snapshot image is embedded unchanged. The builder records all
inputs and checks them again after emission.

The [ABI](abi.json) uses a new private `WDRP0001` observation namespace, not a
network or stored schema. Ordinary stdin accepts 13-byte packets: command byte
`1`, a little-endian `u32` group and a little-endian `u64` absolute deadline.
Each completed call returns exactly 128 bytes. EOF between packets exits zero;
invalid arguments, commands, PID ranges or incomplete packets exit 64. A prior
complete result remains observable if a later packet is invalid.

The private callable entry accepts the same two operation inputs and allocates
its own state. Its opaque live result must be released exactly once through the
matching native release entry. It returns no process-control capability. This
qualification ABI does not admit arbitrary, forged, stale or double-released
pointers. Both ordinary and callable routes invoke the same reaper body. The
normal stdin route cannot invoke the release ABI or supply a result pointer.

## Qualification

Run with the exact pinned HIA compiler, Rust 1.95.0 and existing locked Cargo
dependencies, on Linux exposing the actual task `children` files:

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest hia.tests.test_worker_descendant_reap -v
```

Set `HIA_WORKER_DESCENDANT_REAP_EVIDENCE` to an absolute fresh directory to retain
the complete run in a selected location. Native artifacts, whole original
declarations, compiler output, dependencies, raw stdout/stderr, actual filter
bytes, commands and successful prefixes are retained. An absent procfs children
interface fails the host gate; a fabricated empty snapshot is not admitted.

The gate compares **24 complete-original/native scenarios** and **nine normal
ELF protocol controls**. Positive cases create actual adopted child groups and
check successful reap counts, the still-waitable leader and an unrelated child.
Live leader/child scenarios preserve the original deadline. Actual seccomp errno
controls distinguish proc races, permissions, pidfd failures, leader/child wait
errors and EINTR. No filter injects a successful return, process identity or proc
data. Independent descriptor observations and actual `munmap`/`mincore` results
check release after every returned operation.

The original caller extracts ten complete declarations unchanged from the
retained Worker and freshly compiles them against its exact locked libraries.
Both implementations run in otherwise equivalent owned fixture processes; their
numeric PIDs differ. Results are compared by original error identity and actual
remaining wait authority, not by pretending those separate PIDs are identical.
The original caller supplies no proc data or child list to native code.

Negative controls reject modified machine bytes even when a report relabels
their digest, changed callable offsets, omitted source members, altered complete
original bodies and edited independent assembly. Finite controls do not prove
every scheduling interleaving, allocation failure or architecture. Full Worker
integration, signal/collector composition and all whole-chain gates remain open.

## Exact libc profile propagation

Directory-construction failure precedence is selected by the exact reviewed
libc identity in `worker_subreaper_install/libc_profile.py`. The native image
continues to use direct system calls; the build and qualification host binds
which fixed behavior is compared with its unchanged Rust original. Unknown
libc identities fail before construction or execution.

The builder executes the genuine HIA emitter for both complete compositions,
keeps their complete images and selects the ordinary alias for the current
profile. Both variants have the same 193,432-byte layout and call offsets.

| Profile | Complete reaper SHA256 |
| --- | --- |
| `cleanup-errno` | `504dc756947c2d8f282864dd4bd9213dba6aa5fdb7d94f2a1d05462582d57045` |
| `construction-errno` | `37ed457b16551ac9c110caed7514dac6fc3455dbe8714f8e6545994d7a1e48e5` |

The proc reader, reaper adapter and HIA emitter retain their previous bytes.
Only the embedded snapshot differs between the two images. Build receipts,
the original comparator and transferred-image admission require the same exact
current libc profile. Source capture includes the profile selector. Regression
controls reject the other profile's image, changed profile metadata and an
omitted variant roster; no comparison accepts an alternative errno set.
