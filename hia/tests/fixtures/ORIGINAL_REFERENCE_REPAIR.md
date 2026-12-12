# Exact original references after unrelated Node changes

The original-reference guards in CI run `48856391015` refused two comparisons
before their actual Rust programs ran. The history page comparator still pinned
the previous complete `ingress.rs`. The SQLite descriptor comparator required
the entire live Rust workspace to equal its immutable 1,710-file original
manifest, while the current Node native-auth integration had added five files
and changed three existing Node files.

These repairs preserve the selected original implementations, inputs, modes,
workspace manifest, Cargo lockfile and unchanged SQLite Rust witness. They do
not advance an original-source manifest to the current workspace.

## History page admission

The complete diff from old ingress SHA256
`b04d1c8a2812fb17f8fd7b58c42cd3c430c42babd6889ac89f5d558cd7d07f2f`
to current SHA256
`e8a0c96ac18c53f04143559f8ce93a44e6a1b55b5642a76060b6788ff9e5b964`
is retained in `history_import_page_source_refresh.diff.json`. Its changes concern
the native classical-auth configuration, dispatch, target checks and tests.
The complete `ingress/history_import.rs` and `lib.rs` retain their old hashes.
The sole dependency extracted from `ingress.rs`, `MAX_FRAME`, remains exactly
`const MAX_FRAME: usize = 2 * 1024 * 1024;` followed by a newline.

`history_import_page_source_refresh.json` records the old/new complete-file
identities and byte-for-byte equality of all three extracted dependencies.
Their concatenated 1,178 bytes have SHA256
`e6d9164795436f424b37b4c093a8f049f8e70b977237d5d2cc2341027d91dc63`.
The helper still refuses dirty source files and mismatched complete-file hashes;
it also checks this independent immutable extraction hash and unique matches.
The existing pinned Rust compiler, bounded adapter, original validator body,
semantic case set and Direct/Selfhost comparisons are unchanged.

## SQLite descriptor observation

The unchanged service-settlement original manifest has SHA256
`550069046f636b11b1536aa6fe0f3bf72149d02867f39cd17c53f16417897102`.
Commit `03dbb3a2f33f179aa06978c3029c3ff1c37a0609` has Rust tree
`07aa0e024e9133f8ea152e0d868e5995ba3a8660`: its complete 1,710-path roster and
every Git blob exactly match that manifest. All files have Git mode `100644`.
The older main commit `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` does not match;
it contains only 1,700 paths and differs in eleven additional blob identities.

`sqlite_owner_stat_original.tar.xz` retains every matching original file: a
total of 29,073,850 source bytes. The sorted PAX archive preserves all payloads
and their `0644` file modes; archive uid/gid/mtime are deterministically zero.
Long original paths use only PAX path headers. The compressed archive is
3,813,944 bytes with SHA256
`e6d09e0ef663efc0c09f249cb88b8911f470f829bd2813479ac2bc10adc808cb`.
Its provenance JSON records the exact tree, sizes and uncompressed tar hash.

Qualification reads this pinned archive without extracting paths. It verifies
the complete member roster, regular-file type, metadata, individual size,
SHA256 and Git blob, then independently reconstructs the original Git tree.
It needs neither network access nor old Git objects in a shallow checkout.
Before and after the actual Rust comparison, it still requires the current
entire `trnm-sqlite-io-boundary` crate, workspace `Cargo.toml` and `Cargo.lock`
to match the frozen files in both HEAD and the worktree, including file modes
and the complete crate file roster. Added, missing or linked crate inputs fail.
The existing witness is injected only into the private captured copy; the
current original crate and the retained archive are never edited by the test.

With the immutable historical Git objects available, reproduce the archive:

```sh
python3 -B -m hia.tools.package_sqlite_owner_stat_original --check
```

The packager checks every immutable object and requires the exact compressed
and uncompressed hashes. It has no network fallback and refuses missing blobs.

## Required comparisons and regression controls

```sh
python3 -B -m unittest -v hia.tests.test_node_history_import_page_admission
python3 -B -m unittest -v hia.tests.test_sqlite_owner_stat_reference
```

Both original comparisons remain mandatory; a guard-only run is not reported
as native/original parity. The added controls reject dirty and committed history
source changes, changed or ambiguous extraction, mutable archive/manifest bytes,
current crate/manifests/lockfile changes, mode drift and crate roster changes.
An unrelated current component may evolve while the exact frozen original stays
unchanged. No invalid-pointer or loader behavior is introduced by these controls.


## Current dependency profile after the preserved historical repair

The immutable 1,710-file archive, original manifest, provenance and historical
reader above remain byte-for-byte unchanged. Their historical Cargo.lock is
not rewritten as evidence for the current dependency graph.

The current comparator uses the separate
`trnm.hia.sqlite-owner-stat-current-sources.v1` contract and
`trnm.hia.sqlite-owner-stat-current-source-record.v1` observations. The complete
current Rust tree and both current locks are admitted by the shared current
source profile. Every current Rust path, mode, available Git blob, worktree byte
and reconstructed tree is checked. Git source reads explicitly disable lazy
fetch and disallow protocols; missing source objects are a preparation failure.

The new helper captures the real complete current workspace for the private
build. It does not construct a current reference by replacing a lock inside the
old archive. It separately requires the entire SQLite crate roster/content and
workspace Cargo.toml to match the historical owner bytes. This proves selected
implementation identity only. The graph is current; external native providers,
compiled features and environment provenance still require their independent
original build/runtime checks.

The two normal comparisons use current source capture before and after
execution. Their witness, 160-second child budgets, complete 24 original Rust
tests, Direct/Selfhost checks and artifact assertions remain unchanged.
Historical guards continue using exact historical temporary fixtures and
explicitly reject the old reader on the new lock. The four existing guard
method identities also check current namespaces/records, promotion refusals,
modes and complete rosters; no test method is dropped from its partition.

Source records keep compiled-feature, external-native-build, historical-result
reuse and production/native-qualification claims false. Source controls alone
do not establish the two actual comparisons. Complete qualification must run
on the final fixed combined source and retain actual tool/input/output evidence.
The legacy archive packager is separate; this addition does not change it.
