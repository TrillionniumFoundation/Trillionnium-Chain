# Trillionnium Chain

Trillionnium Chain develops shared version, task, resource and settlement infrastructure for the Hepta intelligent network. The repository contains native Rust components, Cell storage and transport, and an explicit HIA migration candidate. Component implementation, an isolated HIA handoff and an accepted ordinary product route have separate evidence.

The registered stage is `invariant-driven-native-application-candidate`. The current configuration retains unaccepted runtime, work-profile, public-testnet and release boundaries. Read the configuration and generated inventory for their exact meaning; this stage does not erase the native development components that already exist.

## Start here

| Question | Authoritative entry |
| --- | --- |
| What is the technical direction and implementation plan? | [Sole development plan](docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md) |
| What exists and which ordinary product routes are accepted? | [Generated current implementation inventory](docs/architecture/CURRENT_IMPLEMENTATION.md) |
| Which package owns a module or resource? | [Portability and ownership inventory](config/portability-inventory-v1.json) |
| Which consensus and release boundaries are accepted? | [Consensus mainline configuration](config/consensus-mainline.json) |
| What has the HIA migration established? | [HIA audit and remaining whole-project gates](hia/AUDIT.md) |
| How are complete Cell versions described and transferred? | [Complete version](docs/development/specs/pon/CELL_COMPLETE_VERSION_V1.md), [BEP52 peer transport](docs/development/specs/pon/CELL_BEP52_PEER_V1.md) and [storage network acceptance](docs/development/specs/pon/CELL_STORAGE_NETWORK_ACCEPTANCE_V1.md) |
| What connects the ordinary Hepta application and learning loop? | [Existing-owner handoff](docs/protocol/pon-nakamoto-v1/details/HEPTA_HANDOFF.md), [ordinary host handoff](docs/development/specs/pon/CELL_ORDINARY_HOST_HANDOFF_V2.md) and [learning iteration join](docs/development/specs/pon/CELL_LEARNING_ITERATION_JOIN_V2.md) |
| How should integration evidence be interpreted? | [2026-12-31 source audit](docs/audit/CHAIN_SYSTEM_AUDIT_20261231.md) and [four throughput domains](formal/throughput-v1/README.md) |

The development plan is the sole plan. The generated inventory and dated audits are navigation and evidence records. Profile revisions are selected explicitly; a newer transport, research or HIA component does not silently replace the consensus profile or qualify another branch.

## Development entry

Read [the repository development boundary](AGENTS.md), then run the required [preflight](scripts/project-preflight.sh) before editing, building, committing or publishing:

```sh
bash scripts/project-preflight.sh
```

The native Cell development CLI belongs to `trnm-data-availability`:

```sh
cargo run --locked --manifest-path trillionnium/Cargo.toml \
  -p trnm-data-availability --bin trnm-cell -- --help
```

Use the exact workspace, lockfile and documented source-pair/toolchain requirements. This command identifies the development entry; it is not a model execution or acceptance receipt. Read the selected HIA owner's qualification instructions before selecting its optional integration path.

## Evidence and acceptance

Read each observation with its source commit, tree, profile, dependency pair, resource envelope and original success/failure denominator. Historical passing results do not automatically qualify new source. Native transport, complete content readback, typed model load, FinalUse, future-task improvement and settlement are separate acceptance steps.

Preserve failed observations and the existing recovery, resource and artifact owners. Current configuration, the generated implementation view and the HIA audit retain the remaining ordinary-product and whole-project gates. Documentation changes do not close those gates or authorize activation, runtime retirement or removal of a source-integrity check.
