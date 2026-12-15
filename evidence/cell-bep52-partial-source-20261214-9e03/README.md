# Complementary partial Cell sources: bounded normal-path observation

Date: 2026-12-14, America/New_York.

This record supports the [explicit partial-source API](../../docs/development/specs/pon/CELL_BEP52_PARTIAL_SOURCE_V1.md). It records a component candidate, not network or product qualification. The implementation preserves the complete consumer verification and CTS1 admission boundary.

## Exact execution identity

The observed native execution used base commit `c7d2fe849d0b37bc3ad95239efc2b9b5f7e1f685`, base tree `98412fe2cce1250f7606652b0bd1b2ebe49b62d4`, and exactly the eleven formatted Rust files in [frozen-source-manifest.json](frozen-source-manifest.json). The manifest SHA-256 is `ef1b792fd050a37d176dfe0e6c61b0ea6d02a4d037b8b5086cbe7612b89c7af5`. Its execution-before-observation status is intentionally retained unchanged; the result is recorded separately.

The lockfile SHA-256 remained `ec9579d6471ee53e9494423c36fdc51baed76f3563e1c6727ba2bfd876e177da`. Cargo resolved 26 workspace packages and 183 packages in total. The existing Linux x86_64 Rust 1.95.0 toolchain was used. Source and binary interval checks were unchanged. These facts do not certify every file in the later publication commit.

## Results and denominators

| Check | Observed result | Scope |
| --- | --- | --- |
| Workspace `cargo fmt --all -- --check` | PASS | Fixed source graph with the unchanged formatter support file materialized |
| Release Clippy, DA crate, all targets, `-D warnings` | PASS | `trnm-data-availability`, locked and offline |
| New exact unit methods | 2 / 2 PASS | Selected complete pieces and pinned piece-layer behavior |
| New exact example test | 1 / 1 PASS | Complementary sources through complete release and typed output |
| Fixed observer matrix | 6 cases / 12 phases PASS | 3 cohorts, 2 payload sizes, cold and warm phases |
| Retained original normal full-source controls | 2 / 2 PASS | Separate subsequent run, same source, lock and test binary |
| Independent retained-record readback | 97 / 97 checks PASS | Record consistency; zero additional native executions |

The 988 listed library tests are an inventory, not an executed-test count. Only the exact named methods above and in [normal-observation-summary.json](normal-observation-summary.json) were run. No entire retained test-suite or whole-repository qualification is claimed.

The complete matrix stdout is preserved verbatim as [normal-matrix.jsonl](normal-matrix.jsonl): 71,806 bytes, SHA-256 `46577d8548e554b234fb30710ed0d0acf0731212a36c02c493b0a399d4e3cfaa`. Its eight JSON records are the registration, all six cases and the completion record. It equals the corresponding native result rows exactly.

Every input and output element was checked. The separate [integer reference generator](independent-reference-generator.py) reads neither Rust output nor CAS data. Its [retained output](independent-reference.json) matches the full input/output/reference digests and element counts in all twelve phases. This ordinary affine computation validates data delivery and typed use; it is not a model-quality experiment.

## What the six cases establish

Each case has two separate SQLite source CAS files. The same tensor has 3 or 5 complete storage pieces, split 2/1 or 3/2 between sources. During serving there is no complete source CAS or raw complete payload file. Both source peers supply actual payload for that tensor. The other three release members are small metadata members supplied by the first source. The consumer starts with an empty CAS, performs real TCP requests, verifies the complete four-member release, admits the pinned CTS1 snapshot, and checks every typed output.

The original release owner, absolute deadline, cancellation state and cumulative wire/source-work budgets are retained. Source and consumer byte counters agree. Source-work credits in this experiment are resource accounting, not token fees or rewards. All source threads are joined before warm use, with zero new warm connections and zero new warm network bytes.

| Tensor payload | Complete release payload | Cold complete-phase median | Warm complete-phase median | Samples per median |
| --- | ---: | ---: | ---: | ---: |
| 8 MiB + 252 bytes | 8,388,980 bytes | 0.189084111 s | 0.092956437 s | 3 |
| 16 MiB + 252 bytes | 16,777,588 bytes | 0.333868948 s | 0.180818735 s | 3 |

These are same-process loopback observations. Cold means an empty consumer CAS; source pages were touched during preparation and physical disk caches were not controlled. Phase timing includes acquisition, complete readback, admission and computation; fixture construction, partitioning, listener startup and inter-phase source join are outside the phase timer. `acquisition_ns` and `complete_readback_ns` are cumulative milestones from one phase origin and must not be added. Typed admission counters are nested in the same way. Warm processing rate is local verification/computation, not network throughput. Three observations do not support capacity, p95 or p99 claims. Different historical machines and fixtures are not a valid speedup baseline.

## Retained failed observation

The first validation attempt failed when a compiler temporary file hit `/tmp` disk quota and workspace formatting encountered an unchanged fixed-base support source absent from the sparse checkout. The subsequent attempt changed the compiler temporary directory to the isolated task directory and materialized that exact support source. None of the eleven frozen candidate files changed. The original failure remains in the audit evidence, with its digest listed in the summary alongside preparation, successful validation and retained-control archives.

The successful component workflow took 164.640092078 seconds including build/check steps; the separate retained-control workflow took 0.880505 seconds. These values are not transfer duration. The complete native result receipts and matrix stdout are retained in the accompanying audit evidence. Three full command-log archives have fixed remote digests but were not fully collected locally when the source host became unreachable; the initial failed-attempt archive is complete and independently hash-verified. Per-archive collection status is explicit in the summary. A recorded remote digest is not represented as a locally available archive, and no computation was rerun to replace missing log bytes. Operator account configuration is not copied into this public record.

## Reproduction and remaining boundaries

On the fixed base plus the frozen overlay, run the preflight, use the locked toolchain/dependencies, then run the exact commands listed in the summary. The central normal observer command is:

```sh
cargo run --offline --locked --release --manifest-path trillionnium/Cargo.toml \
  -p trnm-data-availability --example partial_release_observer
```

The example has a fixed finite roster and does not submit cloud jobs or access public peers. Initial dependency fetching must finish before offline execution. Recompute the independent reference with `python independent-reference-generator.py`; interpreter metadata may differ while all case digests should remain identical.

Still unqualified: independently operated hosts, WAN behavior, public peer discovery and NAT traversal, persistent custody, repair and epoch turnover, model-learning efficacy, CURRENT/FinalUse, reward settlement, chain capacity and whole-chain post-quantum security. A partial-source observation is not a durable custody lease or permission to activate a release. Existing HOLD, null probability bounds and false qualification flags remain unchanged.
