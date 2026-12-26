# Linux AArch64 Log append owner

This additive platform owner preserves the three original v1 callable entries:
`trnm_worker_journal_append_log_borrowed_v1`,
`trnm_worker_journal_log_append_event_v1`, and
`trnm_worker_journal_log_append_progress_v1`.
The original header and Rust boundary retain their 96-byte result, 128-byte
borrowed frame, unsigned 128-bit timestamp and unsigned 32-bit return code.
There is no clock call in these three entries.

The adapter preserves original admission order, signed size arithmetic, output
alias rejection, native allocation failures, complete encoding before append,
and first-operation status while releasing temporary mappings. It calls
`wjla_encode_hia` and the existing shared `trnm_worker_journal_append_v1`.
The shared Ack append, Reader, filesystem and directory owners remain separate
inputs whose complete original bytes must be bound by subsequent native
qualification. The explicit Cargo selection is described below.

The original Log encoding HIA source and verified Core are unchanged. Its
explicit AAPCS64 f0 wrapper consumes actual synchronous Rust slice extents,
enforces isize::MAX representation limits, rejects nonempty null pointers,
address wrap and mutable aliases, and preserves the u32 Core status. Every Core
instruction and other wrapper is checked against a separately emitted original
bounded reference. Numeric guards do not establish allocation provenance or
liveness; callers must provide live, correctly sized, exclusively borrowed
storage throughout the call.

The authoring generator consumes one complete, fixed, actually assembled
4,016-byte ELF64 AArch64 reference with three exports and two CALL26 imports.
The HIA constructor validates the original eight-byte WJLAPOB1 request and the
complete output capacity, then emits the whole exact reference image. Its
source-owned literal ISA is platform glue; the original HIA encoder continues
to own serialization. The compiler and shared direct API remain unchanged.

Source definition, assembly and object emission are separate from actual
execution. Native original C11/C++17 consumers, borrowed allocation failures,
Rust observations, final ELF binding, Cargo selection, full Worker tests and
retained x64 compatibility each require their own actual evidence. This owner
does not retire original Rust or imply whole-Worker HIA completion.

## Explicit Cargo integration

The profile `TRNM_WORKER_LOG_APPEND_PROFILE=aarch64-direct` requires
`TRNM_WORKER_ACK_APPEND_PROFILE=aarch64-direct` and the Worker's
`worker-task-state-candidate` feature. Both host and target must be native
little-endian 64-bit Linux AArch64. Default and feature-only builds do not
select this profile; the existing x64 selfhost path retains its own selector.

The Log package contains only the two already qualified Log objects. Its
complete source and artifact bindings include the current shared six-object
Ack package. The shared Ack owner provides the only Reader/cache image and
final linker script. The Log loader adds no second script or append owner.
Changing caller sources requires fresh bindings to those actual bytes.

Packaging preserves the complete qualified archive and instruction-producing
sources. Packaging alone does not qualify Cargo or a whole Worker; original
Worker suites, Clippy, ordinary binaries, final ELF binding and retained x64
compatibility require their own complete actual results.
