# Trillionnium-Chain

Experimental infrastructure for a decentralized Hepta network: useful-work research,
deterministic ledger components, versioned model artifacts, bounded peer transfer,
auditable resource accounting and recovery.

**Status: development candidate; not a qualified public network or production node.**
The current work profile, independent security, ordinary Hepta product integration,
future learning efficacy and whole-chain post-quantum qualification remain unaccepted.
Working native components and local tests do not change these acceptance boundaries.

## Start here

- [Documentation index](docs/README.md)
- [Current implementation and actual owners](docs/architecture/CURRENT_IMPLEMENTATION.md)
- [Sole development plan](docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)
- [PoN protocol and experimental boundaries](docs/protocol/pon-nakamoto-v1/README.md)
- [M00–M17 module documentation](docs/modules/README.md)
- [Machine-readable consensus status](config/consensus-mainline.json)
- [Portable source inventory](config/portability-inventory-v1.json)
- [2026-12-07 system audit — 中文](docs/audit/20261207-06bb-system-audit/REPORT.zh-CN.md)
- [Audit observations and retained failures](evidence/system-audit-20261207-06bb/README.md)

## Development

Read [AGENTS.md](AGENTS.md) and run `bash scripts/project-preflight.sh` before changes.
The 26-package Rust workspace is in [trillionnium](trillionnium/Cargo.toml).
Use immutable source identities and the original acceptance conditions for validation;
keep failed and unknown outcomes alongside successes.

Main and active draft candidates are distinct source snapshots. Consult the audit's
commit table and the generated current-implementation document when interpreting
historical plans, branch evidence or component counts.
