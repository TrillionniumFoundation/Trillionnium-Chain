# Complete Rust CodeQL analysis: scoped evidence summary

## Fixed source and provenance

This inventory covers all 890 results in Rust analysis
[`2493150424`](https://api.github.com/repos/TrillionniumFoundation/Trillionnium-Chain/code-scanning/analyses/2493150424),
source [`66585be5b018df47fcc005ea9cb9ef544dd3e88d`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/66585be5b018df47fcc005ea9cb9ef544dd3e88d),
ref `refs/pull/1118/head`, CodeQL `2.27.7`, build-mode `none`.
Check [`160980047685`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/runs/160980047685)
reported 39 new critical-severity alerts; their earlier triage is reused.
Neither that check nor this inventory establishes 39 verified exploits.

The complete SARIF and location/scope inventory were retained in the audit
evidence. This repository summary excludes raw SARIF and internal execution
logs. The 890 records span 107 primary-location files and 873 distinct
rule/file/start-line/end-line intervals. Record counts are not counts of
independent vulnerabilities.

## Rule and source-scope inventory

| Rule | Total | Ordinary source | Test only | Example target | Historical reference | Independent research target |
|---|---:|---:|---:|---:|---:|---:|
| `rust/unsafe-deserialization` | 49 | 14 | 35 | 0 | 0 | 0 |
| `rust/cleartext-logging` | 6 | 0 | 6 | 0 | 0 | 0 |
| `rust/hard-coded-cryptographic-value` | 835 | 3 | 817 | 3 | 11 | 1 |
| **Total** | **890** | **17** | **858** | **3** | **11** | **1** |

Scope was checked against Cargo targets, `cfg(test)`, module declarations,
path attributes and literal includes. In particular, 24 records in example
files belong to test modules. File directory alone does not establish scope.
All 890 primary locations have source and scope records. Static reachability
does not certify a native build, every feature combination or production use.
This triage ran no new Cargo build, test or workflow.

## Ordinary-source locations

The 14 deserialization locations below use the prefix
`trillionnium/crates/trnm-pon-node/src/`. Line numbers refer to the fixed source.

| File | Primary lines | Existing implementation evidence and remaining review |
|---|---|---|
| `ingress/pq_network.rs` | 389 | Bounded wire decoding and provider verification precede the typed response parse. Resource contract and configuration coverage remain open. |
| `ingress.rs` | 635, 1035, 1051, 2260 | Frame limits and typed response/context checks exist. Parse-time resource budgets and corresponding negative cases require review. |
| `ingress.rs` | 2236, 2289–2296 | Bounded frames are parsed into generic `Value`. Downstream consumer types and authorization/owner boundaries remain open. |
| `ingress.rs` | 2807–2810 | A bounded frame is parsed into `Page` and passed to the existing history-import owner. Allocation and full downstream constraints remain open. |
| `ingress/public_v2.rs` | 1454, 1509–1513, 1528 | Cookie, ready and response limits/context checks exist; the response path checks the original deadline before return. Parse-time budget evidence remains open. |
| `ingress/public_v3.rs` | 4027, 4082–4086, 4103 | Profile/operation limits and fixed response checks exist. Configuration coverage and parse-time resource evidence remain open. |

Representative fixed-source evidence: [bounded frame reader](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-pon-node/src/ingress.rs#L894-L919),
[PQ response](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-pon-node/src/ingress/pq_network.rs#L372-L397),
[public-v2 response](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-pon-node/src/ingress/public_v2.rs#L1509-L1565),
[public-v3 response](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-pon-node/src/ingress/public_v3.rs#L4103-L4139).
Length limits and checks after parsing do not by themselves establish peak
allocation, depth, CPU or whole-operation deadline guarantees.

The other three ordinary-source reports locate output-buffer initialization:

| Fixed-source location | Observed role |
|---|---|
| [trnm-mvcc-fee/src/public_evaluation.rs:52](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-mvcc-fee/src/public_evaluation.rs#L43-L54) | Input is checked and the buffer is filled by successful hex decoding before return. |
| [trnm-crypto-primitives/src/pq_auth.rs:125](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs#L118-L131) | SPKI storage is fully overwritten by input copying before the object is returned. |
| [trnm-crypto-primitives/src/pq_auth.rs:279](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs#L278-L283) | The SPKI prefix and remaining output region are filled before return. |

These observations call for owner and rule-model review. An initializer at
these locations does not establish a deployed fixed secret. The six logging
primary locations are in tests and show fixture-result or capacity/length
diagnostics; test scope is not grounds for blanket dismissal.

## Acceptance boundary

No alert was dismissed or changed. No new runtime exploit was verified by
this source review, and absence of vulnerabilities was not established.
Parsing resources, generic `Value`/`Page` consumers and owner review remain
open. Historical and independent targets were inventoried only. Existing
false acceptance fields and exact-source hosted-check requirements remain
unchanged; this summary is neither a new test PASS nor a release approval.
