# Trillionnium Chain

Trillionnium Chain develops the shared version, task, resource and settlement infrastructure for the Hepta intelligent network. The repository contains native Rust components, development owners, Cell storage and transport, and explicit integration candidates. A reusable component or a successful local test does not by itself complete the ordinary product route or qualify a public network.

## Start here

| Question | Authoritative entry |
|---|---|
| What is the technical direction and implementation plan? | [Sole development plan](docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md) |
| What exists and which ordinary product routes are accepted? | [Generated current implementation inventory](docs/architecture/CURRENT_IMPLEMENTATION.md) |
| Which package owns a module or resource? | [Portability and ownership inventory](config/portability-inventory-v1.json) |
| Which consensus and release boundaries are accepted? | [Consensus mainline configuration](config/consensus-mainline.json) |
| How are Cell weights described and transferred? | [Cell model storage](docs/development/specs/pon/CELL_MODEL_STORAGE_V1.md), [Cell P2P](docs/protocol/pon-nakamoto-v1/details/CELL_P2P_V1.md) and [storage network acceptance](docs/development/specs/pon/CELL_STORAGE_NETWORK_ACCEPTANCE_V1.md) |
| What is required to hand a complete version to Hepta? | [Ordinary host handoff](docs/development/specs/pon/CELL_ORDINARY_HOST_HANDOFF_V2.md) and [learning iteration join](docs/development/specs/pon/CELL_LEARNING_ITERATION_JOIN_V2.md) |

The development plan is the sole plan. The generated inventory is a navigation view, not a second plan or an execution receipt. Profile revisions are selected explicitly; a newer research or transport profile does not silently replace the consensus profile.

## Development entry

Read [the repository development boundary](AGENTS.md), then run the required preflight before editing, building, committing or publishing:

```sh
bash scripts/project-preflight.sh
```

The native Cell development CLI belongs to `trnm-data-availability`:

```sh
cargo run --locked --manifest-path trillionnium/Cargo.toml \
  -p trnm-data-availability --bin trnm-cell -- --help
```

Use the exact workspace and lockfile. This help command identifies the development entry; it is not evidence of a complete Hepta model run, payment, learning improvement or production activation. Integration workspaces carry their own source-pair and toolchain requirements.

## Evidence and acceptance

Read each observation with its source commit, tree, profile, dependency pair, resource envelope and original success/failure denominator. Historical passing results do not automatically qualify a new source pair. Native transport, complete content readback, typed model load, FinalUse, future-task improvement and settlement are separate acceptance steps.

The current implementation inventory and configuration retain unaccepted ordinary-product, independent-operation and production boundaries. Check those live files rather than inferring completion from file counts or branch names. Preserve failed observations and the existing recovery and resource owners. Do not activate a consensus profile, retire the old runtime or remove a source-integrity check merely to obtain a passing gate.
