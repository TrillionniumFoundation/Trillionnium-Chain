# Worker process-group signal candidate

This component migrates exactly the existing ordinary Worker cleanup call
kill_process_group(group, Signal::KILL). There is no ordinary pidfd_send_signal
call in this collector, so none is added. The collector's actual group,
original identity checks, Child and pidfd owners, wait/reap operations,
cleanup deadline, error labels and success/error ordering stay unchanged.

## Source and syscall boundary

The pinned self-host compiler emits the callable HIA function
trnm_worker_group_signal_step_hia_v1 from step.hepta. The assembly entry
trnm_worker_group_kill_once_v1 performs exactly one Linux x86-64 kill syscall
62 using the action supplied by HIA. It has no classifier, loop, fallback
or signal policy. The bridge uses fixed stack arrays and returns the original
rustix::io::Errno type. EINTR and all other kernel errors are returned without
retry. It performs no process discovery, allocation, fd operation or wait.

The 32-byte request uses WGS1, phase u32 (0=request,1=response), nonzero group
PID bits u32 at byte 8, zero reserved bytes 12..16 and 24..32, and signed
syscall response i64 at byte 16. A request phase requires zero response.
HIA preserves the exact Rustix negative_pid calculation: wrapping_neg on the
32-bit PID followed by signed extension to the syscall register. The raw
framing preserves all nonzero 32-bit representations; the ordinary API
continues to take the original Rustix Pid. No new target or authority check
is substituted for the original caller.

The 24-byte action is three little-endian u64 words. Request is
[1, wrapped-and-sign-extended negative PID, 9]. Success is [0,0,0].
A raw response -4095..-1 becomes [2,positive errno,0]. Other responses,
invalid magic/phase/length/reserved bytes and PID zero are rejected.
The entire frame is validated before any output write. Invalid input returns
0xffffffff; insufficient output returns 0xfffffffe. Both leave output and
scratch untouched. Success leaves trailing output and all scratch unchanged.

## Selection and measured scope

worker-group-signal-candidate and
TRNM_WORKER_GROUP_SIGNAL_PROFILE=selfhost explicitly select this source-bound
Linux x86-64 component. Unselected compilation retains the original Rustix
call. Three generated metadata files must exist before Cargo builds the
selected or unselected build script. All previous Pipe, Waitid and pidfd
components keep their source and are rebuilt for the same final caller/build
inputs; the new component adds two native objects.

Tests only signal process groups created by this test invocation. They cover
a live created leader and member, an exited but unreaped leader with a live
member, an independent created sentinel group, unchanged held pidfds and
file-descriptor counts, and exact one-call typed errors. Error controls run
in newly created child groups and install a filter which rejects kill before
delivery. Protocol tests never signal the boundary PID bit patterns. The
ordinary collector test verifies the actual selected cleanup call.

Complete default and all-selected Worker crate builds and collector tests
are component evidence. They do not constitute full Worker 9/27/36
qualification, a published parent, production activation or retirement.
Research targets are empty and all nine global gates remain open.
