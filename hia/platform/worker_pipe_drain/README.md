# Native Worker pipe drain owner

This Linux x86-64 static native owner implements the complete unchanged
`unix::nonblocking` and `unix::drain` contracts in
`trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs`.
It owns actual stdout/stderr read descriptors, sets `O_NONBLOCK` while retaining
all other flags, reads the actual pipes, closes each descriptor on EOF, and owns
the returned output bytes. Its checked-in HIA emitter executes with the exact
pinned Selfhost compiler. The emitted executable must equal the independent
assembly reference byte for byte. There is no Rust, Python, libc, dynamic
loader, supplied read result or business-policy callback at runtime.

Each stream gets exactly eight attempts of at most 8192 bytes per drain call.
`EINTR` consumes an attempt; `EAGAIN` returns progress already made. The two
streams share the original 8 MiB budget. An over-budget read is consumed from
the kernel but is neither appended nor debited. Earlier successfully captured
bytes remain available after a later error. The combined helper drains stdout
before stderr and never reads stderr after stdout fails. An absent pipe returns
false; EOF closes its actual owned descriptor and returns true.

The public callable signatures are in `worker_pipe_drain.h`; exact image
offsets are in `abi.json`. A successful adoption transfers two distinct live
read descriptors, or `-1` for an absent stream. Allocation refusal transfers
nothing. All handles and caller buffers must be valid accessible objects.
The standalone borrowed nonblocking entry rejects descriptor integers outside
`0..INT32_MAX` before any syscall, including values aliasing a live fd in their
low 32 bits.
Mutation and release require exclusive access. Views are borrowed until the
owner is mutated or released. A failed native `munmap` leaves a releasable owner
with already-closed descriptors. Rust allocation-failure equivalence is not
claimed: this native ABI reserves two bounded output regions before collecting.

The ordinary executable accepts 16-byte little-endian requests: command `1`
adopts two signed 32-bit descriptors in the remaining eight bytes; commands
`2` prepare, `3` drain stdout, `4` drain stderr, `5` drain both, `6` observe and
`7` release. Each response has `WPIP0001`, one status u64, the ten-u64 snapshot,
then complete stdout and stderr bytes. Partial input and unknown commands exit
64 and preserve preceding response bytes. EOF releases any remaining owner.

Qualification freshly compiles the unchanged original constant and both
complete helper declarations against their exact locked dependencies. Twenty-six
paired cases use actual pipes, including the complete 8 MiB budget, split
stdout/stderr accounting, still-queued data after eight reads, and real kernel
errno refusals. Native C11 and C++17 callers, ordinary executable requests,
descriptor lifetime, mapping release, and the high-bit descriptor alias refusal
are also exercised. Actual output bytes are retained and checked against their
independent fixture patterns, including earlier bytes retained after refusal.

The evidence reader binds exact compiler and case arguments, the actual Cargo
library graph, compiler binaries and raw streams, all native source inputs,
the native compiler/object/shared-emitter bytes, and the eight emitter calls
with before/after buffers. It requires each named C/protocol/callable control
and its raw evidence. Twenty-one deliberately resealed omission/mutation copies
must fail readback; matching original/native summaries alone cannot pass.

This closes the two helper contracts only. Adapter spawning, process-group
signaling, the collection/deadline loop, bounded leader reaping, composition
with the separate subreaper/descendant owners, Worker CLI integration,
cross-platform parity, whole-project retirement and production activation
remain open.
