# R5: explicit ready-set receiver; negative throughput result

The eight source files add a separately selected normal receiver that passes
already complete, fully validated chunks from one original poll round to the
existing bounded batch publisher. The old public entry and product defaults
remain unchanged. All original source Owners, request windows, validation,
memory bounds, absolute deadlines, FULL pager/commit and readback remain.

**The preregistered experiment did not produce multi-chunk batches or establish
a throughput improvement.** Across the two candidate runs, 240 parallel chunks
used 240 successful singleton batches. The declared primary condition's six
paired goodput ratios had geometric mean 0.920436289451, with opposite signs
in the two order pairs. This is a descriptive result from two invocations per
arm, not an independent six-trial efficacy estimate.

See [STORAGE_R5_RESULTS.md](STORAGE_R5_RESULTS.md) for every condition, failures,
limits, contracts and command identities. [ABBA_ALL_OBSERVATIONS.png](ABBA_ALL_OBSERVATIONS.png)
displays all 144 native observations, without filtering. The accompanying
plotting script and JSON preserve the numerical inputs and group summaries.

The [frozen archive](storage-r5-ready-batch-evidence-20261221.tar.xz) has SHA-256
`c8d5dd0719fde6fd174ef8c1f86aa4d024e4bd43b3dd6e1b2c66cbcc90772b30`,
807420 bytes. It contains 204 files listed in its manifest plus the manifest
itself. It includes original stdout/stderr, the first build temporary-space
failure, source-identical recovery, scoped gates, all ABBA observations,
positive compatibility observations, source inventories and independent
checkers. Native binaries remain at the recorded remote paths and are not
inside this archive.

The root review checks the complete archive, source identities, gate streams,
144 observation formulas, singleton counts and primary ratios. Seven offline
independent result files also match their frozen remote counterparts. Ordinary
gate success and offline arithmetic checks do not establish production,
power-loss durability, WAN performance, or whole-chain acceptance.

## Source and publication relation

Native execution used exact `2a51c1393fda8fa42f24fc86c6e37df6121bfb35` plus
the recorded eight source files and the execution-time plan appendix. The
publication parent is `17a270d24baeeb9b3e9b344e391add468f300c7d`.
The intervening commit only added Cell/ext4 documentation and evidence.
All seven replaced source blobs match exactly and the eighth path is new;
the explicit parent binding is included. Publishing new documentation does
not relabel the native run as execution of a later whole-repository tree.

The sole development plan retains both preparation and actual results.
A later bounded service-quantum experiment has a separate fixed-source scope;
this negative result is immutable evidence, not a default activation gate.
