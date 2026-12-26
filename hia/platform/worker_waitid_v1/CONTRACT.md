# Borrowed Worker waitid composition

This Linux x86-64 candidate moves the actual ordinary Worker's two leader
observations and one adopted-child wait to HIA. The baseline is the frozen
6923-file source entry at 4fa93f305488edd3adb7192d3d4683c93f53e6af.
The newer a148b0c21cc5433bcb06a5e684516be0747b0261 collector was read;
its socket, public TCP, six-profile and shell additions do not own these calls.

The actual HIA v8 step owns operation selection, idtype, WEXITED/WNOHANG/
WNOWAIT flags, success-versus-errno and si_pid absence classification.
A single assembly transport supplies syscall 247 and null rusage, without
decisions or retries. No business assembly image is embedded in HIA.

The 160-byte input is WWI1, phase u32, mode u32, id u32, reserved u64,
signed syscall result i64 and 128-byte siginfo. Phase 0 requires zero
result and information. Mode 0 accepts positive signed-32-bit leader PIDs
and requests P_PID with WEXITED|WNOHANG|WNOWAIT. Mode 1 accepts a
borrowed nonnegative signed-32-bit pidfd and requests P_PIDFD with
WEXITED|WNOHANG. There is no P_ALL, group wait, arbitrary options,
blocking wait, PID-based reap, signal, acquisition, duplication or close.
Output is four u64 words: request (1,type,id,flags), completion
(0,has_si_pid,0,0), or error (2,errno,0,0). Invalid requests return
0xffffffff atomically; short output returns 0xfffffffe. Scratch and the
output tail remain untouched.

Pinned rustix 1.1.6 zeroes siginfo and tests its signed si_pid field at
offset 16 for zero. HIA uses that same field, not si_signo or exit code.
Natural success 0 and exact -4095..-1 errno are accepted. EINTR remains
a typed rustix::io::Errno; original caller loops retain all retry choices.
The borrowed adopted-child call still ignores successful optional status.
Original identity checks, leader group pin, deadlines, kill, Child wait,
OnceLock installation and cleanup precedence remain intact. Installation's
capability probe retains its original waitid because its diagnostic exposes
the complete WaitIdStatus. No synthetic status or repeated probe is added.

Rust keeps Child and OwnedFd ownership and aligned zeroed siginfo storage.
Selection requires worker-waitid-candidate plus the exact
TRNM_WORKER_WAITID_PROFILE=selfhost source-bound archive. Unselected
builds retain original rustix calls. Unsupported selection and invalid
native framing refuse instead of using a silent fallback.

This component is for a later source batch, with actual_parent unset.
Nine global gates remain open. Component tests do not establish full
Worker 9/27/36, combined Native/Node qualification, cross-platform parity,
retirement or production activation. Failed observations remain preserved.
