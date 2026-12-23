# Cargo cache restoration and original 808 release-selection evidence

## Completed cache preparation

Desktop job `1a2a2beb114-d253-12c14` succeeded. The source checkout remained at `a5c88c2d22a23b5a613ad8369684fb3bd09b8362`.

The job ran preflight, checked the absolute Rust 1.95 Cargo executable, then ran `cargo fetch --locked --manifest-path .../trillionnium/Cargo.toml`. Networking was enabled only for that fetch environment. The original qualifier's offline settings and registry configuration were retained.

Both exact original default/selected metadata commands then passed with `--locked --offline --filter-platform x86_64-unknown-linux-gnu`: 29 workspace members and 138 resolved packages each. The selected node and boundary features were exactly `default` and `hia-node-init-io-native`. No build, test, or research command ran in this preparation job.

All 57 recorded source identities remained unchanged: the 23 candidate sources, 29 package manifests, workspace manifest, lockfile, and three frozen recorder/environment sources. HEAD, the semantic index, Cargo configuration, settings/source receipts, and Cargo/Rust executable identities also remained unchanged.

The cache gained 16 archives, each matching its existing lockfile checksum:

- clap_lex 1.1.0
- id-arena 2.3.0
- leb128fmt 0.1.0
- rsqlite-vfs 0.1.1
- shell-escape 0.1.5
- socket2 0.6.1
- sqlite-wasm-rs 0.5.5
- wasip3 0.4.0+wasi-0.3.0-rc-2026-01-06
- wasm-encoder 0.244.0
- wasm-metadata 0.244.0
- wasmparser 0.244.0
- wit-bindgen-core 0.51.0
- wit-bindgen-rust 0.51.0
- wit-bindgen-rust-macro 0.51.0
- wit-component 0.244.0
- wit-parser 0.244.0

No pre-existing cache archive changed or disappeared. The 2,049 existing registry source-package trees also had no additions, removals, or content changes in the observed interval. Per-archive lengths and checksums are retained in `dependency-cache-restore-v1/cache-changes.json`; actual download output is in its `commands/002-cargo-fetch-locked/stderr.raw`.

The previous Native V1 qualification failure remains a failed original observation. Successful offline metadata establishes cache readiness; it does not establish the later six-ELF or whole-chain qualification result. The parent agent owns Native V2.

## Eight original release-selection methods

Desktop job `1a2a2c56fa3-d253-12c93` succeeded. It listed and directly executed exactly eight existing methods under `cell::residency::release_selection::tests::`, using `--nocapture --test-threads=1`. Actual result: **8 passed, 0 failed, 0 ignored, 0 measured, 995 filtered**, with a libtest duration of 4.48 seconds.

The retained DA test ELF's full SHA-256 matched the unchanged earlier `8089632b9307882fdade69e20d951bcdcf6d3d15` receipt:

```text
7aee7e1778fe2b525b77d121a16d8afff214ac166dfbf1f435a4285bad34cfc0
```

Its measured size was 162,619,568 bytes before and after this run, and the SHA-256 remained unchanged. **The historical receipt did not separately record an ELF length.** This evidence explicitly records that limitation and uses the historical full-file SHA-256 as the retained-binary identity. No historical size observation was invented.

The current host checkout was a5c88c2, but the executed binary remains labeled as original 808 source. Cargo was not invoked and nothing was rebuilt. This run is not qualification of a newly compiled a5 binary.

The eight methods cover complete model/environment switching, shared-chunk reuse, stale/ABA/foreign tickets, incomplete successors and actual tensor mismatch, cancellation/deadline/budget preservation, explicit upgrades, complete context pins, task cancellation, and restart behavior. The restart case confirms that restoring cached bytes does not restore selection authority; it does not close the persistent Hepta CURRENT integration gap.

## Retrieval integrity and scope

`storage-followup-evidence.tar.gz` is the unchanged 300,682-byte transfer archive, SHA-256:

```text
6be386f4012b9633aa17edad7a57e4abe6bbe74c9b13e64260f7dd8b78d9bfc7
```

All **29 included original files** match the remote byte lengths and SHA-256 values. They contain every command's raw stdout/stderr and JSON, source/lock/config identities, cache changes and archive inventories, and the complete eight-method evidence. Both jobs' complete durable process outputs and terminal states are additionally retained under `jobs/`. The two local controller copies were checked against the exact shell-launch command text.

The compact archive intentionally omits six large semantic-index raw dumps and two complete inventories of existing registry source files. All eight remain intact at the desktop paths listed in `remote-manifest.json`, with their exact sizes and hashes. It does not claim to transfer those excluded files.

Remote originals are under:

```text
/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223/dependency-cache-restore-v1/
/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223/release-selection-original-808-v1/
```

Local verification is recorded in `retrieval-receipt.json`. These tasks did not modify repository source or reports, registry configuration, runtime deadlines, or the original evidence files.
