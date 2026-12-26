# Native caller fixes and preserved first-pass execution

This folder retains the actual x86-64 Cargo execution of
`fb533828c6ea15e9711baea9df7b2a43748490c7`, the defects found by that run,
and fresh TCP publication after the caller fixes. Source publication and
complete execution of a later successor remain separate observations.

## First-pass Cargo observations

The [bounded summary](fb533828-native-qualification-r1.summary.json) records
16 stages: 13 passed and three failed. All 4,733 captured file identities
matched before and after execution. The
[raw archive](fb533828-native-qualification-r1.tar.gz) and its
[content index](fb533828-native-qualification-r1.index.json) retain complete
logs, the original failures, source identities, and the separate corrected
status-test invocation.

| Actual scope | Observation |
| --- | --- |
| Worker shell, decisions, and combined pipe profile builds | Passed |
| Worker command-runtime filter | 19 passed; the remaining tests were filtered |
| Node TCP composition filter | 7 passed |
| Node initialization marker filter | 4 passed, 1 subprocess-only ignored entry |
| Node owner-fence filter | 3 passed |
| Combined ordinary Node and Worker executable build | Passed |
| Native executable inspection | Both are ELF64 x86-64 PIEs with separate RX/RW loads, non-executable stack, RELRO, and immediate binding |

The marker entry `initialization_marker_special_file_child` is ignored by
the top-level harness because its original parent test invokes it explicitly
with `--ignored --exact`, a private working directory, a 30-second bound,
and a required completion sentinel. The original annotation remains intact.

The three original failures are retained individually:

1. The Ack diagnostic regression exposed an invalid-Unicode error-column
   mismatch. Commit `7afff1eb6fb4d45c2daf5957d2c88ee579b01bc3` fixes that
   public-reader position and preserves the complete fragment bound. Its
   [six-test native regression](../integrated-node-worker-x64-20261226/ack-diagnostic-native-regression.json)
   is a separate Linux AArch64 observation.
2. The first initialization error-boundary filter selected zero tests. The
   runner rejected that empty result. The corrected original
   `node_init_io::status_tests` invocation passed all three tests against
   the same `fb533828` source.
3. Strict combined Clippy found an unused `std::io::Write` import when the
   new TCP I/O profile was selected. The import now follows both native
   feature gates while remaining available to ordinary Rust writers and
   tests. No lint suppression is added. The exact edited file passed
   [Rust 1.95 formatting](ingress-rustfmt-result.json).

## Actual TCP regeneration

The original transport producer binds 25 source files. Its manifest was
stale for Node's Cargo feature table and `ingress.rs`. The unchanged original
producer emitted a new archive in an independent source copy. The
[comparison](retained-tcp-republication-comparison.json) and
[producer receipt](retained-tcp-republication-receipt.json) record identical
machine bytes for both original members and the complete 17,182-byte archive.
The [installation readback](retained-tcp-root-installation.json) checks all
25 physical input identities against both integration checkouts.

The newer borrowed TCP I/O composition also ran its genuine producer after
the import fix. Its [publication result](tcp-composition-republication.json)
records all nine successful commands and an unchanged 17,184-byte archive.
The differing archive identities belong to distinct retained carrier formats.

Both feature gates continue to select the established original transport
precedence. Complete successor execution includes a separate simultaneous
selection of both TCP features and their original profile selectors.

## Exact formatting admission and native consumers

The [format delivery](format-delivery.json) and
[47-file raw evidence archive](format-native-evidence-r1.tar.gz) retain the
seven locked, offline Cargo executions and three unchanged original native
reader tests. All commands succeeded. The original reader run took 19.778
seconds with three tests, no failures, errors, or skips. Its Bench observation
contains 32 stateless cases, 28 actual Rust oracle candidate files, and both
direct and selfhost backends.

| Cargo scope | Main unit tests passed | Additional observations |
| --- | ---: | --- |
| Bench default | 13 | Two integration tests |
| Bench epoch selected | 16 | Two integration tests |
| Bench report selected | 17 | Two integration tests; 42 original/selected CLI persistence comparisons |
| Mempool default | 153 | Complete retained integration and subprocess suites |
| Mempool native selected | 157 | Complete retained integration and subprocess suites |
| SQLite default | 23 | One integration test |
| SQLite native selected | 26 | One integration test |

The SQLite runs retain their four original finite-native ignored controls;
those controls are not counted as executions. Real Rust 1.95 formatting checks
cover the six current source files and Bench's build script. Four original
producers regenerated M05, M15, Bench epoch and Bench report archives, all
byte-identical to the retained machine products. The
[installed production readback](format-installed-production-readback.json)
checks all 35 M05/M15 source entries against both integration trees. The
[independent root readback](format-root-installed-readback.json) checks the
complete 853-input reader closure in both trees.

## Current ARM64 producer composition

The [seven-role receipt](arm-seven-role-receipt.json) and
[complete exported evidence](arm-seven-role-export-r1.tar.gz) describe actual
Linux AArch64 production on the current combined Worker source. QEMU was not
used. Each original producer kept its command roster and strict source checks.

| Role | Bound inputs | Original producer commands |
| --- | ---: | ---: |
| Process | 49 | 34 |
| Clock | 34 | 10 |
| Task | 51 | 15 |
| Ack | 70 | 9 |
| Log | 104 | 5 |
| Flush | 409 | 8 |
| Snapshot | 48 | 23 |

All seven producers passed. The composed source maps contain 621 distinct
physical input paths. The
[root preinstallation check](arm-seven-role-root-preinstallation-readback.json)
verified their exact bytes and declared modes against both integration trees,
including Log's references to the freshly produced Ack metadata. The
[installation check](arm-seven-role-root-installation.json) then verified all
14 changed generated metadata/binding files. Seven archive files and three
linker scripts remained byte-identical.

The [source-union record](arm-source-union-installation.json) identifies the
269 files brought into the primary checkout and the 19 already-identical
files. Its only textual overlap was the canonical development plan: the
unchanged original prefix and both complete additions were retained. The
[current source-pin record](current-source-pin-refresh.json) preserves all
3,878 current aggregate entries and updates only the six changed registered
sources. Historical versioned correspondence records are unchanged.

These ARM records establish current native component reproduction and source
binding. The complete default, feature-unselected and jointly selected Worker
executions use a later shared final commit and remain separately recorded.

## Final integrated Node publication

The [current Node publication](combined-node-publication.json) genuinely
regenerated all six groups against the combined source. Its 5,428-input source
table has SHA256
`435ca86adce34ca67b0d0992968795bf56bb071c354a965e6bd664a717fb9f6b`.
The [independent readback](combined-node-independent-readback.json) verifies
that every captured source agrees between the primary and ARM integration
checkouts, all 18 installed generated files match the producer, and the six
archives containing 49 objects are byte-identical to the previous actual
publication. The canonical source roster and all original archive validators
remain unchanged.

The [file identities](file-identities.json) identify the copied observations.
The first-pass failures, subprocess-only test entry, and scoped filters remain
visible; these records do not constitute whole-chain retirement or a complete
successor Cargo qualification.
