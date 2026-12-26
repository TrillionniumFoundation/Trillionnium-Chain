# Two complete versions under one durable owner

This experiment uses the public M09 API at
[660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e).
It combines the [complete-version catalog](../../../trillionnium/crates/trnm-data-availability/src/cell/version_retention.rs)
with the [physical store](../../../trillionnium/crates/trnm-data-availability/src/cell/retention.rs).
The synthetic inputs extend the [existing unit fixtures](../../../trillionnium/crates/trnm-data-availability/src/cell/version_retention/tests.rs)
to exercise two different model generations and one shared environment through seven separate Unix processes.

The owner can reconstruct both pinned versions without the original caches.
One expired version keeps the environment reachable after the other version
retires. Once the last duty retires, all three slots can be freed. The catalog
retains the copy history.

## Reproduce

Run from the root of a full checkout. Python 3.11+ suffices for the first
two commands. Rebuilding also needs Cargo, Rust, a C toolchain for SQLite,
and a temporary directory with local filesystem locking. The reference
environment was Linux x86_64, Rust 1.95.0. Use a fresh Cargo target directory
when comparing builds from different source trees.

```sh
d=tests/experiments/cell_durable_versions
python3 -B "$d/run.py" --verify
python3 -B "$d/test_versions.py"
CARGO_BUILD_JOBS=1 CARGO_TARGET_DIR="$(mktemp -d)" python3 -B "$d/run.py" --offline
```

Omit `--offline` to fetch missing dependencies. The launcher builds a release
example in a temporary copy with the unchanged Cargo.lock. It accepts a
single Cargo example executable, starts a fresh process per phase and checks
the complete sequence against the expected counters. Each process opens
the catalog with the minimum anchor written outside its directory by the
previous process. The launcher deletes disposable output caches after each
phase and deletes the corresponding publisher directory before either
complete-version acknowledgment is reconciled. An unexpected input left in
the working directory stops the run.

## Observed sequence

Each original model is a different 4,080-byte file. The two 128-byte
environment references have exactly the same manifest and physical contract.
Three 4,096-byte slots are available. The first reservation claims its two
slots before the payload copy completes. The copy counter is cumulative.
All numbers below come from [the seven records](phases.jsonl).

| Phase | Operation | Pending | Acknowledged and unretired | Allocated bytes | Copied bytes | Verified cache reads |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Reserve A and copy model A | 1 | 0 | 8,192 | 4,080 | 0 |
| 2 | Reopen, copy the environment and close without acknowledging the release | 1 | 0 | 8,192 | 4,208 | 0 |
| 3 | Reconcile A from its objects, read A, reserve B and copy model B | 1 | 1 | 12,288 | 8,288 | 1 |
| 4 | Reconcile B without a publisher and read both versions | 0 | 2 | 12,288 | 8,288 | 2 |
| 5 | At height 150 retire A and its model. Shared environment collection is refused | 0 | 1 | 8,192 | 8,288 | 0 |
| 6 | Read B, retire it and release its two now unreferenced objects | 0 | 0 | 0 | 8,288 | 1 |
| 7 | Reopen and check the final inventory and both retirement results | 0 | 0 | 0 | 8,288 | 0 |

Each read populates a new cache, verifies both independently specified loader
contexts, checks the complete version commitment and compares all 4,208
payload bytes. The Rust fixture compares the packer's manifests with a
separate one-chunk TCM1 encoding. No repair is charged. The catalog remembers
two versions and three physical objects. The version lease ends at height
100 and object leases end at 120. A post-expiry local integrity read checks
retention only. It grants no authority to serve or use that version.

The seven exits are clean. The external anchor is local test state, without
an independent witness. The experiment excludes crash recovery, power loss,
host diversity, availability over time, actual model execution, independent
funding, CURRENT selection and release consensus. The payloads are synthetic
byte strings. The other [rolling release experiment](../cell_rolling_release/)
exercises typed tensors and network transfer separately.
