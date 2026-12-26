# Explicit AArch64 Snapshot reads in the ordinary Worker

Select `worker-ingress-snapshot-candidate` and set
`TRNM_WORKER_INGRESS_SNAPSHOT_PROFILE=aarch64-direct` on a native, little-endian
Linux AArch64 build. Without the profile, the feature keeps the original Rust
read path. Unsupported profiles, missing features and other host/target pairs
are refused. The other Worker selectors keep their existing behavior.

The six original static objects are packaged through the unchanged native
builder. The archive, all members, complete source map, four generated files
and source-owned reader layout are bound before linking and read again before
Cargo receives the selection. The final executable uses the complete original
RX/RW reader mapping; its six full text regions, relocations and private symbols
are checked against the exact native objects. Runtime libraries must match an
independently authenticated, same-source default Rust executable.

The ordinary `load_ingress_snapshot` entry uses the original v3 ownership API,
the unchanged 22-field DTO adapter, and the original UTF-8/JSON error factories.
The six existing consumer regression tests cover values, raw digest and Unix
paths, lifetimes, error priority, stale CAS interaction and parallel reads.
No JSON decoder or second journal read is introduced in the selected adapter.

Saving snapshots and performing CAS remain the original Rust operations.
The separate `load_ingress_records` entry, ordinary stdin transport, unselected
and x64 behavior also retain their existing paths. This source definition does
not itself qualify Cargo, a whole Worker, a retired Rust package or whole-chain
activation. Actual package, Cargo and refusal results are recorded separately.
