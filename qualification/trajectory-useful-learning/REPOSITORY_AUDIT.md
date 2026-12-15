# Trillionnium-Chain: trajectory learning and useful-work audit

Date: 2026-12-14, America/New_York.

## Finding

The proposed architecture is consistent with the repository's original product
direction: authorized task experience, local compatible updates, independent
evaluation, composition, public release and subsequent use. The existing code
already supplies meaningful pieces of this path. It has not established an open,
self-organizing foundation model or a publicly qualified useful-work consensus.
The immediate implementation target is a bounded, independently measurable learning
and release loop with existing Hepta owners.

Two source snapshots were examined separately:

| Snapshot | Scope and observed inventory |
|---|---|
| Main `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | Complete tracked-tree inventory: 41,834 paths, including 36,222 evidence paths, 2,576 formal paths, 1,700 native-workspace paths and 363 documentation paths; 26 retained Rust crates; no `.hia` or `.hepta` paths. |
| HIA candidate `f11f84e83efb62e46dd8e1b23fc58fb041af00ec` | Complete tracked-tree inventory: 48,313 paths, 7,947 under `hia/`; 1,005 `.hepta` sources, including 616 in `hia/src`, 385 in `hia/platform`, three in `hia/storage` and one CI fixture. The language's sources use `.hepta`, so a `.hia`-only search would miss them. |

The audit covers the complete package/ownership inventory and targeted semantic
reading of work verification, native Cell execution/training, model evidence,
composition/evolution, evaluation rounds, task windows, artifact transport,
release identity, owner handoff and HIA kernels. It is not a claim to have reread
every historical log or executed all Rust/HIA tests. The two snapshots' historical
receipts retain their own source identities. No original worktree was modified.

The machine [mainline record](../../config/consensus-mainline.json) declares
`runtime_implemented`, `work_profile_qualified`, `production_candidate`,
`public_testnet_ready` and `release_ready` false. This is a statement about complete
qualified integration, not an assertion that no executable native node exists.
[Release readiness](../../RELEASE_READINESS.md) explicitly distinguishes native
development components from the missing public product acceptance.

## Existing implementation and its actual limits

| Area | Actual implementation | Remaining gap for the proposed system |
|---|---|---|
| Work verification | [W1](../../trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs) validates a challenge-bound, fixed-size integer matrix relation by full replay. | Computation equality does not establish learning benefit, authentic demand or a lower bound on the cheapest legal producer. The work profile remains unqualified. |
| Task binding | [Qualified task admission](../../trillionnium/crates/trnm-crypto-primitives/src/qualified_work_task.rs) pins source, demand, authorization/withdrawal and availability context, and binds a checked product to an output meter. | The owner pins are explicit trust inputs. The decoder's exact 4,096 field elements represent one linear contraction, not a whole LLM or a user's permission. |
| Native Cell execution | [Cell verifier](../../trillionnium/crates/trnm-pon-node/src/cell_native_v1.rs) independently redoes source preparation, all five work tiles, output, model/state transitions and ordered segments. | This is a three-class, 257-feature integer family. Successful verification does not consume an operation, commit a checkpoint, install a release, execute a tool or grant FinalUse. |
| Cell training | [Execution](../../trillionnium/crates/trnm-pon-node/src/cell_native_v1/execution.rs) computes squared-error derivatives and masked/clipped momentum updates. Frozen coordinates preserve both weight and momentum. | Router gradients are explicitly zero; recurrent/discrete state has a stop-gradient boundary. This is neither backpropagation through time nor a general neural operator trainer. |
| Complete model evidence | [Native evidence](../../trillionnium/crates/trnm-mvcc-fee/src/model_evidence_v3.rs) loads actual candidate, parent and fixed control coefficients and recomputes full predictions. | Its gain score is a bounded correctness difference on a fixed public retrospective dataset. Native result records retain prospective, independent and public-reward flags as false. |
| Composition | [V4 composition](../../trillionnium/crates/trnm-mvcc-fee/src/model_composition_v4.rs) sums compatible full parent-relative deltas, checks the whole bundle and leave-one-out contributions. | At most four components; exact cancellation checks are not general functional-copy detection or Shapley fairness. Utility of an isolated Cell is not utility of its composition. |
| Structural evolution | [V5 evolution](../../trillionnium/crates/trnm-mvcc-fee/src/model_evolution_v5.rs) changes base, router, experts and a nonempty three-bit mask under explicit bounds and actual current-parent loading. | The mask is an executable small graph, not arbitrary neural-circuit growth or a learned hierarchy. The profile explicitly leaves arbitrary topology and fresh-data activation false. |
| Evaluation records | [Public evaluation](../../trillionnium/crates/trnm-mvcc-fee/src/public_evaluation.rs) supports frozen rosters, commit/reveal, deterministic closure and bounded conflict/appeal records. | Different signed keys do not establish independent administrators or truthful private evaluation. Records explicitly retain `objective_model_quality=false`. |
| External task windows | [Task windows](../../trillionnium/crates/trnm-mvcc-fee/src/model_task_windows_v1.rs) admits owner-signed, content-checked windows with exact model-family bindings. | At most eight windows and 32 rows per window, installed before genesis in the explicit development profile. This is not continuous live registration or hidden future-task custody. |
| Artifact distribution | [Cell availability](../../trillionnium/crates/trnm-data-availability/src/cell.rs) has content-addressed pieces, bounded transport, retention, repair, dependency closures, tensor and residency interfaces. | Pinned bytes and configured peers do not establish independent long-term custodians, a beneficial model or permission to use it. |
| Reproducible release | [Model root](../../trillionnium/crates/trnm-data-availability/src/cell/model_root.rs) binds the release closure, router commitment and parent lineage. | A root alone neither parses a usable full neural model nor selects CURRENT or grants FinalUse. |
| Hepta handoff | [Signed handoff](../../trillionnium/crates/trnm-research-protocol/src/hepta_handoff.rs) binds operation, artifact/family, generation, registry/withdrawal heads, task/evaluation/export scopes and payload under exact receiving-owner context. | The ordinary authorized trainer/evaluator/selection/use chain must supply and consume these facts. A chain entitlement cannot authorize a second external effect after reorganization. |

Concrete source locations underlying these findings include W1 lines 24–29
and 445–480; native Cell lines 233–269 and 630–667; Cell training lines
116–265; evidence lines 303–443; evolution lines 33–70; task-window lines
14–17 and 378–414; and handoff lines 40–60 and 285–307. These refer to the
pinned main source above, not a later branch.

## Whole-repository responsibility coverage

The [maturity registry](../../config/pon/module-maturity-v1.json) covers all 18
modules and 39 procedures. Every module has a native component and executable
contract; all 18 still have `native_product_integrated=false` and
`independent_accepted=false`. All 39 ordinary product entrypoints are null in
that registry. Those flags are a qualification inventory, not a meaningful
percentage of implementation completion.

| Modules | Reviewed ownership | Relevance to this proposal |
|---|---|---|
| M00–M01 | `trnm-types`, `trnm-protocol`, crypto, governance guard | Typed events, model/update formats, signed commitments and exact arithmetic. |
| M02–M04 | Native Node consensus, checkpoint ownership, peer lease/transport | Ordering, branch selection, recovery fences and bounded transport; no model-quality oracle. |
| M05–M08 | Mempool, executor, MVCC, native state/reorganization | Idempotent contribution submission and branch-specific entitlement, with local effects retained independently. |
| M09 | Data availability and Cell release/storage owners | Full model closure delivery and repair; bulk tensors and intermediate activations belong off the hot ordering path. |
| M10–M11 | Worker agent, research protocol, task kernel, verification profiles, oracle | Authorized contribution lifecycle and explicit evidence classes; fresh independent evaluation is still required. |
| M12 | Service settlement and escrow | Finite reserved liabilities and once-only claims; no reward for an unqualified reported gain. |
| M13–M15 | State import, native client/Node, release bundle | Reproducible consumption, exact retry and recovery; current local use authority remains external to the chain. |
| M16–M17 | Control plane, benchmark, audit events and formal experiments | Candidate research and measurement. Advisory decisions or microbenchmarks do not establish public throughput or model efficacy. |

The [sole plan](../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)
already states the desired task-to-learning-to-model loop at lines 5179–5195,
the shared base/organ/Cell/router design at 5244–5256, and the real ordinary
product-loop acceptance at 5711–5789. Existing implementation should be composed
through those owners rather than replaced by parallel registries or another
receipt-only control plane.

## What useful work must mean

Four different claims need different evidence:

1. **Computation:** the declared operation was evaluated correctly on pinned inputs.
2. **Learning:** the candidate's parameters changed according to a specified update.
3. **Utility:** a complete candidate improves preregistered independent tasks and
   respects retention, resource, authorization and serving constraints.
4. **Consensus work:** a fresh work identity has the required, independently
   qualified cost assumptions and is valid under the actual parent branch.

W1 and bounded Cell replay address the first claims. Independent paired evaluation
addresses part of the third. None of these alone establishes the fourth. A failed
or no-update learning attempt may still contain mathematically valid work; a useful
old adapter is not fresh consensus work. Keeping these distinctions preserves
ledger liveness when updates cease to improve and preserves honest no-update
decisions when improvement is uncertain.

The existing [economic design](../../docs/protocol/pon-nakamoto-v1/ECONOMICS.md)
already separates block work, adopted-model rewards and funded service payments.
Its root-work budget and nullifiers prevent a known contribution's accounting
from multiplying across aliases, but unknown controllers and near-copies require
their separately declared assumptions. Hidden-holdout scores remain attested trust
inputs unless a concrete verifiable evaluation method is supplied.

W1 proof bytes are exactly `4 + 3*64*64*4 + 32 = 49,188` bytes. Native Cell replay
uses five such proofs: 245,940 raw proof bytes before its other model, state and
encoding overhead. Full replay is also not succinct verification. The practical
design therefore batches contribution/evaluation commitments and settlements;
it does not route each token, Cell message or whole-model gradient through the
chain. Sparse execution, local feature caches and bulk model distribution are
off-chain data paths.

## HIA candidate: real progress and remaining boundaries

The separate [HIA candidate](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/f11f84e83efb62e46dd8e1b23fc58fb041af00ec/hia)
has substantive typed assembly sources. Its
[toolchain lock](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f11f84e83efb62e46dd8e1b23fc58fb041af00ec/hia/toolchain.lock.json)
pins Hepta `f33d8da316de8fdf27b504371f1a5310997ff548`, language
`hepta.hia.program.v8`, assembly `hia-asm.v1`, target `x86_64-linux-gnu`.
Examples inspected include the complete pure consensus work/target arithmetic,
control-plane value methods, native model candidate admission and the Q24
ridge-residual kernel. Source signatures expose typed read/write buffers and
explicit effects; they are not just files renamed from Rust.

The exact [migration manifest](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f11f84e83efb62e46dd8e1b23fc58fb041af00ec/config/hia-migration-v1.json)
lists 558 kernels and 188 native foundations, with seven additional foundations
in its [additions manifest](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f11f84e83efb62e46dd8e1b23fc58fb041af00ec/config/hia-migration-additions-v2.json).
All 26 original Rust packages remain unretired. `whole_chain_native`,
`old_stack_can_be_removed` and `production_activation` remain false. Its nine
open whole-project gates cover system I/O, durable Node, cryptography, Node
integration, original service budgets, cross-target support, model loop,
consensus research and complete retirement. Kernel counts are not completion
percentages or fresh execution receipts.

The [QRR1 kernel contract](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f11f84e83efb62e46dd8e1b23fc58fb041af00ec/hia/src/verification/Q24_RIDGE_RESIDUAL.md)
is particularly relevant to a small frozen-feature head. It checks one coordinate
of a four-dimensional ridge normal residual using Q24 coefficients and Q48
Gram/right-hand-side values:

\[
r_i=\sum_{j=0}^{3}w_jS_{ji}+2^{24}\bigl(L(w_i-p_i)-T_i\bigr).
\]

This is the Q72 residual of the ordinary regularized normal equations, with
`L` the Q24 ridge coefficient. Its 96-byte input and exact signed 128-bit output
support a three-feature-plus-bias head, subject to the declared numeric bounds.
The kernel checks that a supplied residual equals the computed residual; a
correctly reported nonzero residual also passes. Solver accuracy therefore needs
a separate residual norm/tolerance and the positive-definite regularized objective
argument. The kernel is neither a matrix solver nor evidence that all neural
training can replace backpropagation.

This continuation also [executed the actual Rust-to-HIA bridge](HIA_BRIDGE.md).
The new native Hepta fitter learned a three-feature-plus-bias, two-action head
from 12 synthetic rows. All eight exact Q72 residuals matched the original HIA
kernel compiled by its pinned native compiler and an independent integer oracle.
Four exact-solution controls, one truthful large nonzero residual and one incorrect
residual declaration behaved as specified: 14 controls in total. A separate exact
rational calculation bounded the fitted head's regularized objective gap. The
[machine record](HIA_BRIDGE_RESULT.json) pins every source/compiler/artifact and
retains the numeric inputs and outputs. This closes the bounded four-coordinate
arithmetic bridge; it does not qualify wider heads or a useful model.

HIA can usefully express bounded head updates, exact residual verification,
efficient local routing, typed ports and deterministic release/ABI operations.
It does not establish data sufficiency, teacher correctness, useful graph growth,
evaluation independence or a GPU/NPU speed advantage. Those require separate
algorithms and measurements on the relevant execution target.

## Research gate added by this continuation

[The paired episode gate](README.md) makes the statistical part concrete:
candidate freeze precedes challenge admission; failed or cancelled trials retain
exposure and trial cost; whole-model references and semantics are fixed; known
duplicates cannot increase sample size or contribution count; target and retention
cohorts use one-sided bounded-loss intervals with explicit per-plan alpha spending
and an owner obligation to allocate the lifetime budget across successive plans;
every resource dimension has its own cap. Actual author identity, independence,
measurement authenticity and installation are deliberately still checked by the
existing owners, not inferred from submitted JSON.

This closes an offline statistical-contract implementation gap. It does not close
the remaining ordinary product bridge, independent prospective learning, autonomous
topology discovery, public consensus qualification or full HIA retirement. The
integration should bind real experiment outputs and actual installed-parent
readback before considering any adopted-model or reward claim.
