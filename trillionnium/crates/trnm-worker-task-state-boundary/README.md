# Experimental static Worker task-state boundary

This internal crate hosts one Linux x86-64 Selfhost call; it provides no
filesystem, task dispatch, submission, or deployment authority. The retained
Worker takes and holds the original sidecar, checks the named input inode and
4,096-byte capacity, and parses with Serde. The adapter then takes only the
old unsigned ID and returns the new ID and complete candidate JSON bytes.
The original atomic writer takes that slice directly without Serde re-render
or retry. The original lock is still held throughout. Successful publication
uses the original mode, rename, file synchronization and parent synchronization.

From a normal checkout and with locked dependencies available:

```sh
cargo build --manifest-path trillionnium/Cargo.toml --offline --locked -p trnm-worker-agent
TRNM_WORKER_TASK_STATE_PROFILE=selfhost cargo build --manifest-path trillionnium/Cargo.toml   --offline --locked -p trnm-worker-agent --features worker-task-state-candidate
```

The regular build neither includes nor links the bridge. The Cargo feature alone
makes the build capability available but still leaves the original Rust path,
including when enabled by `--all-features` without a profile. A set profile
requires the named feature and a supported target; a wrong, empty, or unsupported
profile refuses at build time. An explicitly selected candidate never retries
with the Rust writer. The process environment at CLI run time cannot select or
change the backend. Do not use this candidate in production.

The native member is an x86-64 ELF relocatable with no imports. It comes from
`hia/src/worker_agent/task_state_advance.hepta`, source SHA-256
`c2d98be27ead133f92716cbab7ecb4cc00626e2cc4b3143e5d4423500b38fbd9`
using the pinned Selfhost compiler
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.
Pristine member SHA-256 is
`637bd44ab83cb0282a91781e87c511b8c4e53ba61b0630dfb793288f97911579`.
GNU binutils `objcopy --redefine-sym f0=trnm_worker_task_state_hia_v1`
namespaces the sole global function; deterministic `ar crsD` with member
`task_state.o` builds the 5,006-byte archive. The stock ABI returns `u32` and
uses 8/51/17-byte disjoint input, output and scratch spans. The offline Cargo
build asserts the source and complete bundled archive hashes and does not
depend on regenerating it with the host's binutils. The separate qualification
rebuilds the archive, checks code section identity and exact symbol/import
inventory, and compares Rust/default/candidate publication on actual Worker
CLI processes:

```sh
python3 -B -m hia.tests.check_worker_task_state_normal_cli
```

The independent Direct backend remains qualified only via the separate
disposable original-CLI harness, not selectable in this normal bridge.
