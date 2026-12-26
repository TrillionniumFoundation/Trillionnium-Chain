# Current-source Hepta selected Cell bridge

This separate, opt-in integration package compiles the original V1 bridge and all three original integration-test targets against the exact current dependency source pair. It does **not** join the normal `trillionnium/Cargo.toml` workspace or change the project boundary, Chain consensus, activation, effects, permissions, or wire format. The V1 crate and historical lock remain separately identified and are not qualified for this dependency pair.

## Source and dependency contract

- Chain dependency source: `fbd312511e40a0c3e647ef62260a0c2ba3a2b67b`.
- Original V1 bridge Rust sources and test targets: donor `c8cdaf300e5d690c890e6811e90ad783f03c8763`. No donor evidence archive copied.
- Unchanged sibling Hepta workspace: `1bce98a6658fda4be816f29649c84c1b386a988e` of `TrillionniumFoundation/hepta-private-ci`; the sibling checkout is named `hepta-private-ci`. No Hepta implementation or workspace manifest is vendored here.
- Rust `1.96.0` (`ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96`), Linux x86-64 GNU. Hepta's reachable `getrandom 0.2.17` patch is explicitly retained; a dependency workspace's patches are not inherited. Current Chain protocol uses `thiserror 2`, so only `thiserror 1.0.69` and `thiserror-impl 1.0.69` are removed from the donor profile lock. The remaining package versions and checksums are unchanged.
- The all-platform lock contains 142 records. Linux target-filtered metadata resolves 97 packages: 7 real path packages and 90 checksum-pinned registry archives. Independent archive SHA-256 comparisons passed 90/90.
- Current manifest Git blob `eb228f269a36c82d7a4305dca584ea065943c002`; current lock blob `87da65e80ae3b6c83d909e9db6e2c39fd027aa43`. Their SHA-256 values are in the observation below.

Use the exact source dependencies above, retain the original workspace inheritance and sibling directory structure, and verify tracked inputs before and after running the native commands. These commands use the real source files and lock, not mocks or historical evaluation output:

```sh
cargo +1.96.0 metadata --locked --offline --filter-platform x86_64-unknown-linux-gnu --format-version 1 --manifest-path integrations/hepta-selected-cell-current-source-v1/Cargo.toml
cargo +1.96.0 test --locked --offline --manifest-path integrations/hepta-selected-cell-current-source-v1/Cargo.toml --test source_root_current --test current_source --test durable_revocation -- --test-threads=1
cargo +1.96.0 clippy --locked --offline --all-targets --all-features --manifest-path integrations/hepta-selected-cell-current-source-v1/Cargo.toml -- -D warnings
cargo +1.96.0 fmt --manifest-path integrations/hepta-selected-cell-current-source-v1/Cargo.toml -- --check
```

## Local current-source observation (not hosted CI or production approval)

All three original integration binaries were compiled from the actual source pair and all 24 tests passed, including the nine real TCP member reads, exact sealed file descriptors, current-head-change refusal, writer-drop reopen, and durable authorized Revoke that closes the original selected owner without refunding reservations. Project preflight, target-format check, and strict all-target/all-feature Clippy passed. The first sparse materialization lacked the original embedded work-profile file and failed compilation; the exact immutable config blob was restored and the second attempt passed. No source gates or tests were relaxed.

See [`validation/current-source-observation.json`](validation/current-source-observation.json) for observation identities and test counts. Local run hashes identify the actual observed output; they are not hosted check statuses, transferable qualifications, or archived raw logs. Changes to either source pair, original test bytes, platform or lock require separate qualification. No distributed source authentication, model efficacy, final-use authority, mainnet activation or full-chain qualification is asserted by these tests.
