# Snapshot checked-scan delegate repair

The canonical checked digest-scan entry had grown from 3758 to 7506 bytes when receipt reconciliation was added. The private snapshot delegate and its binding receipt still described the earlier source. Current-source admission was reproduced failing before this repair; the hosted general-state-import job had reported the same failure.

The repair copies the complete current function, changing only the declaration from f0 to sp_checked_scan. The exact original source hash, byte count, complete-body comparison, imported dependency graph, original Rust sources, locked dependencies, test deadlines, and public snapshot ABI remain enforced.

## Actual execution

[report.json](report.json) binds five passing methods, 67.13128340896219 seconds of producer elapsed time, and 6620 unchanged materialized repository files. [raw-evidence.tar.xz](raw-evidence.tar.xz) retains the original failure receipt, complete test logs, source maps, original/native qualification reports, source snapshots, native artifacts, and public call streams. [raw-members.json](raw-members.json) binds every regular archive member by size and SHA256. The large intermediate Cargo target directory is excluded; original executable identities and actual build observations remain in the archive and on the recorded host.

The full existing Snapshot custody gate returned scoped SEMANTIC_PASS: 12 controls, 132 native public calls and 21 actual original Rust invocations. The complete checked-digest and real commit-ACK/reconciliation modules also passed. The two source controls accept the exact current delegate and reject the earlier source pin, a changed original source, and a stale request-dispatch body. These source controls do not substitute for runtime execution.

## Caller contract and source evidence

Both the coordinator and checked delegate continue to require two buffers of exactly 1048576 bytes. Receipt bytes occupy [8192, 8681); the reconciliation mode occupies [8960, 8968). These regions fit the existing allocations and do not overlap coordinator custody state beginning at 900000. The full original/private-native custody run and the actual standalone commit-ACK/reconciliation run validate the two affected calling contexts. No allocation or ABI capacity was enlarged.

The original checked source is SHA256 4ab153692b1afba195aa4ba90ec50e068096edf5327b04036fa96a38b802613f. The old hosted failure is job [147637568119](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/48056821223/job/147637568119), source 7f164fa54e46e382f321f8dacced8857af1bbbbe; its retained snapshot artifact is 16303136809. The current-source failure was separately reproduced against parent f21e8e106fc15ae2fd180fb54f99d3b1b34064ee before editing. Frozen code was tested before the sole-plan entry, its one reviewed PQ plan-blob pin, and this evidence directory were added; no whole-commit hosted PASS is asserted.

## Remaining gates

The original strict snapshot report still says FAIL with seven required controls not executed. Full physical Snapshot qualification, the full 100-million-row capacity, source finality, application-root recomputation, production Node qualification, hosted integration, and Rust retirement are not authorized by this scoped result. All 26 original packages remain, zero are retired, and all nine whole-project gates remain open.
