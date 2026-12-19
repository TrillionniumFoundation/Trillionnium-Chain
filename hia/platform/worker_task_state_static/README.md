# Standalone static Worker task-state boundary

This is an independently buildable, offline Rust-to-HIA boundary for the
Worker task identity and canonical durable JSON. It has a standalone Cargo
workspace and lock, and does not change any tracked Worker or root workspace
code. It is not an enabled Worker release or a package-retirement claim.

With the pinned Rust toolchain and this lock's dependencies already fetched:

```sh
cargo test --manifest-path hia/platform/worker_task_state_static/Cargo.toml --offline --locked
TRNM_WORKER_TASK_STATE_PROFILE=selfhost cargo test   --manifest-path hia/platform/worker_task_state_static/Cargo.toml --offline --locked
```

With no profile, the callable safe interface reports that the candidate was
not selected and the archive is not linked. Profile `selfhost` is explicit,
build-time only, and restricted to little-endian Linux x86-64. Unsupported
profiles and corrupted source or archive refuse at build time. The executable
environment cannot select a new backend. There is no runtime loading, IPC,
filesystem access, pointer escape or Rust writer retry within the boundary.

The input is one little-endian `u64`. The sole fixed borrowed-buffer function
takes disjoint 8, 51 and 17-byte allocations. Success yields a little-endian
ID followed by complete, canonical pretty JSON including the terminal LF.
The boundary checks extent, result identity and canaries, but does not parse or
render the JSON. Exhaustion is distinct from a broken native response.

The bundled hex archive is 5,006 bytes, SHA-256
`35032eac69ec1de97556e53bbbfd2821f3cd7e8581308b91eba9d3eb91b15786`.
It is derived by compiling the exact Worker HIA owner with stock Selfhost,
namespacing its sole `f0` via GNU `objcopy --redefine-sym
f0=trnm_worker_task_state_hia_v1`, then packing member `task_state.o` with
deterministic `ar crsD`. Its code section remains byte-identical. Cargo binds
the complete bundled archive and exact HIA source; verification re-emits it
from the compiler and checks the original/renamed objects and symbol roster.

Run the source-bound whole-call verification with the pinned Rust and HIA
toolchains and frozen Worker lock dependencies available:

```sh
python3 -B -m hia.platform.worker_task_state_static.qualify
```

That command links this actual static library into a disposable, separately
verified Rust Worker build. Its sole journal splice keeps the real original
lock, inode checks, Serde input limits, atomic write and synchronization. The
candidate's success bytes go directly to that writer. Both the original and
static-linked binaries use the ordinary pull-task and run-once routes,
including concurrent allocation, fresh-process read, refusal precedence and
unchanged no-submission behavior. The Direct backend has separate ABI and
disposable Worker evidence; this boundary deliberately does not admit it.
