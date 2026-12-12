# DA socket portability: retained macOS evidence

This package records an ordinary macOS build and three normal controls for actual
commit `3950844bab5c0347de0d456c03476f895a7c266f`, tree
`0d31204f26c7810f06dfc91f52516f773040f7bb`. Its direct parent is the retained
ML-DSA 0.1.3 candidate commit `b96732a64989089fa2579e075025da82f9ec3f0e`.
The commit changes two files, with 61 insertions and 8 deletions:

- `trnm-data-availability/.../peer/parallel/setup.rs` configures Apple socket
  descriptors before connecting and retains the original `socket_with` creation
  flags on Linux. Its SHA-256 is
  `69d38df19663d3ce4e67c2b055d8a8355c2528c99ef62c0e8268beb827ddbd3c`.
- `trnm-pon-node/examples/support/distributed_source_inventory.rs` adds the
  previously omitted, already tracked Runtime527 candidate configuration. The
  unchanged original generator produced this seven-line addition only after
  the complete 1,837-path Git/physical input set had been checked. Output SHA-256:
  `24bcf47a615d3c8855cd5cb1423b595af5757941370547c2ca38ed4ca0818402`.

The Apple implementation owns the descriptor privately, sets close-on-exec and
nonblocking flags, and returns it only after both operations succeed. Error paths
drop the `OwnedFd`. Setting these flags after creation is not atomic with a
concurrent process-wide fork/exec; the documented caller exclusion assumption
remains. The test establishes the returned kernel flags, not that exclusion.

## Observed execution

The original durable native job is `1a260ebdd96-10ced-4fe4`, request key
`trnm-6e512-da-socket-macos-native03`, on `aarch64-apple-darwin` with Rust 1.96.0.
It terminated with exit 0. Before and after execution, 1,926 actual committed
input paths, modes, Git object identities and SHA-256 values matched.

The retained raw outputs and receipts establish:

- Locked, offline `cargo check --all-targets` passed for crypto primitives,
  protocol, data availability and MVCC fee consumers.
- Workspace `cargo fmt --all -- --check` passed.
- Locked, offline Clippy for those four consumers and all targets passed with
  `-D warnings`.
- The DA library test binary compiled with 994 listed tests. Exactly three
  normal controls ran: returned IPv4/IPv6 kernel flags, healthy concurrent peer
  requests, and valid reversed block replies with the original short tail.
  All three passed. The other 991 tests were not executed in this task.
- The actual Cargo metadata output is 699,574 bytes, SHA-256
  `8337f19f08255d80be44e9aee943ba62edc44dab11d1be5b8106a6a874590a3f`.
  Its original command, working directory, 28 manifest/lock inputs, source
  commit/tree and platform remain in the retained records.

The earlier `candidate01` preparation failed at an ordinary Git commit because
the private copy had omitted the source repository's partial-clone metadata.
It compiled no code and ran no tests. Its original exit, error output and status
are preserved. A new `source02` identity copied the observed original metadata,
verified actual supplemental Git objects and ran the unchanged inventory
generator. Neither old failures nor the original b967 native failures were
rewritten.

## Byte-preserving archive and offline restoration

`original-evidence-cas.tar.xz` is **1,604,016 bytes**, SHA-256
`fe92c41de999184598ebdf07bc12bbead1c472b8ead925d89eeffcf93f37935c`.
The tar stream is **35,051,520 bytes**, SHA-256
`ac7aba8366efcc571fcfb9f1f496e23c22659e985892b8e5276fecef47f9c4ec`.
Its `INDEX.json` is pinned to SHA-256
`fee0b83037bc3b5444ee5e6e030250277cae26c61bff2d4ca2d652e9cbd68692`.

The index maps **294 retained original files** to **163 distinct byte objects**
under `objects/sha256/`. Only byte-identical content is deduplicated. Every
original relative path, original absolute path, byte count, hash and mode is
retained. The collection contains the failed preparation, source continuation,
successful native stage, actual Git export and the original owner scripts.

Use Python 3.10 or newer with its standard library:

```bash
python3 -I -B verify_original_evidence.py original-evidence-cas.tar.xz
python3 -I -B verify_original_evidence.py original-evidence-cas.tar.xz --restore /absolute/new/empty-evidence-directory
```

The optional destination must not exist. The reader checks every original byte
object and restored file, 88 command receipt/stream bindings, all three raw
normal-test outputs, the 1,926-path before/after source maps and the preserved
preparation failure. It performs no network access, package installation,
application execution or Git source read. It does not provide independent
attestation of remote execution. The retained original h responses separately
record the observed durable job and terminal state.

**Retention boundary:** five large `git cat-file --batch` stdout streams were
deliberately not retained by their original commands. Their original receipts
explicitly set `stdout_retained=false` and retain the actual returned byte count
and hash. The per-path source maps, actual Git commit and exported Git objects
remain available for source correspondence. This archive preserves that
boundary and does not pretend to reconstruct those missing historical streams.
All original compiler and selected-test stdout/stderr bytes were retained.

The independent local restoration run recorded in `VERIFY_EXECUTION.json` and
`VERIFY.stdout` passed with exit 0. Its scope is byte preservation and retained
receipt correspondence. It grants no additional runtime qualification.

## Scope

All qualification and production activation flags remain false. These are local
normal correctness controls, not cross-region throughput, an independent-provider
availability campaign, a 72-hour durability run, full-model execution, consensus
security proof or whole-chain post-quantum qualification. The separately
identified Linux execution is not retroactively included in this macOS archive.
