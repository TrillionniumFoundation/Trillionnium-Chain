# Exact Mprime snapshot gate and publication evidence

Qualified source: 756a624131304e07d4b4e9aebe5ebf1d09762aa3 (parent 4d4654453b4d0e5ea105105cfb20e19af8a87454).
The 4,231 original qualification inputs and the integration/preflight additions are
stored as exact Git blobs from that commit. The source manifest independently binds
all bytes. The later artifact-only Lprime successor is not represented as a new CI run.

The retained observations include the initial sparse-input preparation failures,
then all 51 partition checks and all 4 actual snapshot tests, followed by the final
migration pass after materializing the unchanged retained-history index. The actual
Rust snapshot executable, native ELF images, complete raw streams, dependency outputs,
command logs, build receipts and source manifests are included without moving targets.

Both Mac publication attempts are retained: the first SSH connection timeout and the
successful ordinary fast-forward push through ProfHepta with strict host verification,
followed by two independent Git remote reads. No forced update was used.

This archive does not claim whole-workspace or whole-chain CI PASS. Original baseline
failures and unrelated pending requirements remain independent observations.
