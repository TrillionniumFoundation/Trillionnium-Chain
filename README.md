# Trillionnium Chain

Trillionnium Chain develops Proof of Neuron (PoN) consensus and content-addressed
Cell distribution for a distributed Hepta learning system. This repository contains
executable candidate components, protocol specifications, source inventories and
retained experimental evidence. The current work profile is experimental and
production activation remains disabled.

## Documentation entry points

The [development plan](docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)
is the sole development plan. Use the following documents to find the implementation
and the evidence that applies to the checked-out source.

| Question | Source of record |
| --- | --- |
| What is being built, and in what order? | [Development plan](docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md) |
| What does this checkout actually implement? | [Current implementation and explicit profiles](docs/architecture/CURRENT_IMPLEMENTATION.md) |
| Which component owns each responsibility? | [M00–M17 modules](docs/modules/README.md) and [portable source inventory](config/portability-inventory-v1.json) |
| What are the consensus and wire contracts? | [PoN protocol](docs/protocol/pon-nakamoto-v1/README.md) and [shared ledger procedures](docs/protocol/pon-nakamoto-v1/details/LEDGER_WIRE.md) |
| Which work relation is currently implemented? | [Work profile](config/pon/work-profile-v1.json) |
| Which implementation and acceptance gates remain open? | [Module maturity](config/pon/module-maturity-v1.json) and [system security blockers](docs/security/SYSTEM_SECURITY_BLOCKERS_V1.md) |
| What performance work has actually been observed? | [Throughput observations and their boundaries](formal/throughput-v1/README.md) |
| Where are source-bound observations and their limitations? | [Executed local evidence](evidence/pon-v1/README.md) |
| How do contributors preserve project boundaries? | [Development instructions](AGENTS.md) and [project boundary](PROJECT_BOUNDARY.json) |

Two retained conditional research continuations have their own contracts: the [signed W1 execution receipt origin](docs/research/PON_W1_EXECUTION_RECEIPT_BRIDGE_V1.md) and the [joint lifetime/service finite model](docs/protocol/pon-nakamoto-v1/details/JOINT_LIFETIME_SERVICE_V1.md). Neither establishes native qualification or authorizes deployment.

The [documentation index](docs/README.md) provides the broader navigation. The
current implementation page is generated from the existing registries; update its
source registries and use the repository's generation checks when changing it.

## Read implementation and acceptance separately

The work profile records the exact proof relation, framing, verification rule and
known limitations. Its `production_eligible` and `external_hardness_acceptance`
fields are false. A complete relation check establishes that a candidate satisfies
that relation; work-cost, public consensus and useful-model claims still require
their respective acceptance evidence.

For every result, preserve the commit, dependency lock, profile, input data, host
resources and measurement interval that produced it. A local replay or synthetic
transfer is evidence for its stated workload. Confirmed transaction throughput,
useful compute throughput, full-version model loading and adopted model quality
are different measurements. Consult the original failure records and resource
limits alongside successful observations.

Historical source locks identify historical results. Changes to dependencies,
protocols or executable inputs need current-source validation. Keep historical
observations under their original identity rather than changing their pins to
match a later checkout. The [module maturity](config/pon/module-maturity-v1.json)
and [security blockers](docs/security/SYSTEM_SECURITY_BLOCKERS_V1.md) remain the
entry points for outstanding acceptance obligations.

## Hepta integration and model distribution

The intended system joins candidate computation, independent evaluation, public
ordering, Cell availability and local model use. Cell content verification and
consensus confirmation establish different facts from a model's quality or an
application's permission to perform an external effect. Integration must preserve
Hepta's source-owner and final-use authority, including durable revocation and
recovery. Chain reorganization must not rewind local operation or revocation
history.

Read integration evidence against the exact Chain and
[hepta-private-ci](https://github.com/TrillionniumFoundation/hepta-private-ci)
commits named by that evidence. A bridge or a proof observed on one source pair
does not establish acceptance for a newer pair. The protocol, implementation
registries and blocker documents above define the applicable scope.

## Branches and development

Relative links on this page describe the current checkout. HIA migration also has
a separate [native development branch](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/feature/chain-hia-native)
with its own [migration inventory](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/feature/chain-hia-native/config/hia-migration-v1.json).
Evaluate its whole-chain and retirement gates on that branch; individual native
kernels do not establish that the retained stack can be removed.

Read [AGENTS.md](AGENTS.md) before making changes. On an allowed development
branch, run the original boundary check before edits, builds, commits and pushes:

```sh
bash scripts/project-preflight.sh
```

Preserve concurrent changes, original qualification boundaries and failed
observations. Use Git history for retired material. The repository's current
development and verification instructions govern any change to source,
dependencies or generated documentation.
