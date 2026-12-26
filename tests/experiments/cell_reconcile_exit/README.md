# Interrupted acknowledgment of a complete retained version

This test exercises the existing TCA3 complete-version owner and its TCR1
physical object store at public commit
[660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e).
The test covers interruptions at public callback boundaries during
[reconcile_version](../../../trillionnium/crates/trnm-data-availability/src/cell/version_retention/owner.rs#L281).
It does not modify the store, catalog, protocol or any existing test.

## Reproduction

Run from the root of a full checkout. The first two commands check the
saved observations with Python 3.11+. The third builds the Rust fixture
and invokes independent processes. Use Rust 1.95.0, a local Linux filesystem,
Git LF text files, Cargo and a native C compiler. Remove `--offline` if Cargo
still needs to download pinned archives. The output includes only deterministic
counters. No runtime threshold is inferred.

```sh
d=tests/experiments/cell_reconcile_exit
python3 -B "$d/replay.py" --verify
python3 -B "$d/test_replay.py"
CARGO_BUILD_JOBS=1 CARGO_TARGET_DIR="$(mktemp -d)" python3 -B "$d/replay.py" --offline > fresh-exit.json
cmp fresh-exit.json "$d/observations.json"
```

The launcher checks the digest of the [original fixture](../cell_durable_versions/versions.rs),
renames its driver to clean_main and appends [the controlled exit driver](exit.rs).
Cargo builds the resulting example under a name derived from its source digest.
The launcher only operates in disposable directories. A preliminary run using
the earlier shared example name picked up a different executable while waiting
for the build lock. That attempt stopped while parsing its arguments, before
any recovery observation. It is excluded.

## Two independent initial states

1. After the first two phases, the owner has copied model A and its runtime.
   There is one pending version. The external catalog anchor is generation 1.
2. After the first three phases, A is acknowledged and B is pending. B has a
   distinct model and references the existing runtime. The anchor is generation 3.

For each state a clean call counts all public callbacks, including the nested
physical object checks. Each individual interruption then starts with newly
created directories and the same prefix of clean processes. The two publisher
directories and prior output caches are absent before reconciliation begins.
Only the owner directory and the separately stored anchor remain.

At the selected callback, the dedicated child flushes a marker and calls
`std::process::exit(91)` without unwinding the Rust stack. The parent requires
both that status and the exact marker. Another process opens the owner with
the original anchor, checks the inventory, reconciles twice, compares the two
entire acknowledgments and verifies all retained versions from fresh caches.
The external anchor must remain byte-identical throughout the test. No
publisher can supply bytes to the reconciliation API.

## Results

The final two callbacks bracket the call to seal_ack. The penultimate point
precedes the catalog transaction. The last point follows the committed change
and its readback, before the API returns to its caller.

| Target | Pending on restart | Already acknowledged on restart | Final generation | Initial copies charged | Slots charged | Payload checks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 35 | 1 | 2 | 4,208 bytes | 8,192 bytes | 36 |
| B with shared runtime | 35 | 1 | 4 | 8,288 bytes | 12,288 bytes | 72 |

All 72 interruptions reached the specified callback. The 70 pending cases
advanced exactly one generation on recovery. The two committed cases kept
the generation already reached by the first process. All 72 repeated
acknowledgments matched. Reconciliation left the fixed copy charge unchanged
and repair counters at zero. All 108 cache reads compared 4,208 bytes each.
These are event counts from the same finite set of scenarios, without any
claim of independent failure probabilities.

The experiment does not interrupt an in-flight SQLite or filesystem call.
It covers process exit, with no loss of the operating system's page cache.
It omits power loss, replacement of the external anchor, multiple machines,
live authorization and concurrent writers. In particular, the
[upper storage service](../../../trillionnium/crates/trnm-pon-node/src/store/storage_service/version.rs#L292)
has independent accounting steps. This is not a joint recovery result for
the M12 ledger or a claim of authorized use.
