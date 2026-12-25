# Native Task-bound Cell computation: development observation V1

This source candidate follows the sole [development plan](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
The explicit namespace is `pon-native-cell-task-computation-dev-v1`.
It joins the existing [native Cell verifier](USEFUL_CELL_NATIVE_V1.md) to the
original [native Task operation owners](NATIVE_TASK_OPERATION_V2.md).
It adds no consensus transaction, journal event, CLI dispatch, worker process,
cost receipt, monetary transition, adoption or FinalUse permission.
Native qualification is pending until a separately identified run supplies it.

## Prior commitments, without a circular task

`cell_native_v1::task_binding_dev_v1::owner_commitments` validates the bounded
canonical OwnerAdmission before any native reservation. OwnerAdmission has no
native Task, operation, parent or future Cell contract field. Its request ID
and Cell state scope are prior owner identifiers. A producer cannot insert a
future parent: unknown fields and noncanonical bytes are refused.

The mapping is exact:

| Original TSC1 field | Frozen computation |
| --- | --- |
| `request` | Plain SHA-256 of the exact canonical OwnerAdmission bytes |
| `model` | Decoded initial `before.model_artifact`, already checked against the complete canonical model |
| `input` | Domain `…/input`, canonical ordered `inputs` array including every ID, origin, exact lowercase UTF-8 content hex and label |
| `evaluation_protocol` | Domain `…/evaluation-protocol`, canonical object containing original `cell_profile`, `input_profile` and complete `policy` |
| `qualified_work` | Domain `…/qualified-work`, canonical object containing original `cell_profile`, exact `work_target`, `full_w1_proofs: 5` and `verification: "full-replay"` |
| `output_spec` | Domain `…/output-spec`, canonical object containing original `cell_profile`, new `claim_schema` and the ordered result names `output`, `after_state`, `after_model`, `segment_root` |
| M12 `target_scope` | Exactly the frozen `evaluation_protocol` commitment |

Here `…` is the full new namespace above. These are source-byte and declared
policy commitments, not provenance, independent labels, reuse licenses, real
customer demand, physical meters or scientific quality evidence. The complete
original provider, payer, budget, fee/dispute policies and deadlines remain
bound by the existing TSC1 contract digest. They are not replaced by the table.

Canonical JSON uses sorted object keys, no whitespace, ASCII strings, exact
signed/unsigned integer numbers and no floats; arrays preserve order. Source
UTF-8 travels as its exact lowercase hex. The existing `pon_wire::hash` framing
is SHA-256 over `TRNM-PON1\0`, the little-endian u16 byte length and bytes of the
domain, then each part's little-endian u32 byte length followed by those bytes.
All domains and payloads here are far below these length widths. The request
SHA-256 alone deliberately uses no domain framing, matching the exact owner pin.

The [independent encoding generator](../../../../scripts/experiments/native_cell_task_computation_dev_v1/encoding_vectors.py)
and [frozen vectors](../../../../trillionnium/crates/trnm-pon-node/tests/data/native_cell_task_computation_dev_v1.json)
fix all six prior commitments and the native context encoding. The generator
performs no native execution, training, reservation or scientific evaluation.

## Concrete Node context after reservation and begin

`Node::native_cell_task_expected_dev_v1` reads the real funded Task, existing
Node pins and one verified M12 snapshot. It requires a retained reconciliation
for the exact binding and the actual current journal head equal to the latest
retained checkpoint, not merely containing a historical prefix. It verifies
the original native reservation and begin through the existing owner replay.
The Task must still be reserved, have full escrow and no delivery, and be
strictly before its original delivery height. This narrow pre-cost stage also
requires no cost, completion, delivery or payment event in M12.

The Cell parent is the Node pin's original `started_at`. A restored journal's
`Pending` may describe a later block; it cannot replace the original begin.
The original begin block **and generation** must still be active. Consequently
a later block or reorg can refuse this development observation even if a
historical calculation remains valid. This patch does not extend the task
window or supply a long-lived worker lease.

The new native context is domain `…/native-context` over the canonical object:

```text
{
  "binding_hex": lowercase hex of the complete canonical M12 Borsh binding,
  "original_begin": the verified Node started_at anchor,
  "original_reservation": the verified Node source anchor
}
```

Each anchor contains its actual network, parameters, genesis, block, state
root, height and generation. The Borsh binding contains all six Hash fields
and the exact resource-cap variant/values. `binding.id()` alone is insufficient
because it omits the network context. These values are injected only by the
concrete Node; ExpectedCellTask has private fields, no Deserialize and no
public context/schema setter.

The new bound Cell contract is domain `…/contract` over two length-framed
32-byte parts: original unbound Cell contract ID, then native context digest.
Its claim schema is `…/claim`. The original challenge and segment calculations
already bind the Cell contract, so replaying raw bytes from another Task or
operation fails. Existing unbound constructors, claim schema and golden
behavior remain unchanged; neither namespace silently accepts the other.

Different Task-bound proofs can still share arithmetic results or reusable
proof subcomponents. New domains establish identity, **not new worker
execution, distinct information, incremental useful work or new measured cost**.

## Observation and two-owner freshness boundary

`Node::observe_native_cell_task_computation_dev_v1` constructs its expected
context again from the real owners, then invokes the complete native Cell
verifier with `ingress::now`. It accepts no caller verifier, successful flag or
caller clock. All five W1 proofs, source preprocessing, arithmetic, routing,
state, sampling, declared training and result relations remain mandatory.

Before preparation and after computation it checks the original Node active
epoch/data_version, actual funding anchor/row, complete pin set, retained
reconciliations and exact current M12 head. It also rechecks the real wall
clock after those reads. Postchecks reject a journal append or native change;
they do not hold one atomic transaction across two SQLite owners. Changes
after return remain possible. The observation is bounded evidence, not
atomic external FinalUse or a transferable freshness capability.

The private `NativeCellTaskComputationObservationV1` exposes inspection only,
has no Deserialize and cannot be passed as a typed cost/completion/payment
grant. Its report is bounded by the original 4 MiB Cell claim limit. Repeated
verification performs no Node or M12 writes, cannot consume another begin,
and cannot spend escrow. The original computation remains accessible for
audit; exported JSON has no authenticated reimport path.

All missing facts stay explicit: actual remote worker execution, independent
work, provenance, runtime attestation, physical costs, independent evaluation,
current signing-key revocation, current consumer authority, actual use,
FinalUse, gain bonus, chainwork eligibility and production activation remain
false. Funding expiry/refund is not signing-key revocation. There is no new
method calling `record_costs`, `complete`, settlement or an arbiter signer.

## Authored correctness controls and qualification scope

Ten source controls cover seven acceptance classes: fixed prior/context
encodings; real Node positive/read-only replay on both backends; cross-Task,
operation/source/model/policy refusal; malformed/forged evidence refusal;
historical versus live time and original begin/recovery fencing; exact two-owner
postchecks after actual computation; and no execution/cost/use/payment authority.
A compile-fail example separately prevents JSON deserialization into the
private observation type.

The foreign M12 control appends through a second actual journal connection
after full native replay and invokes the exact production postcheck. The
native-epoch control changes actual native state before that postcheck. These
test the production check function; they are not a claim of a simultaneous
cross-database atomic observation or a remote operator trial. Synthetic cost
values in that negative control are explicitly caller declarations used to
change a real journal, not measured costs produced by this bridge.

Qualification must retain the complete original native Cell and native Task
integration targets, all ten new controls and their actual names, the private
type compile-fail check, unchanged Cargo graph/lock, strict Clippy and pinned
format/source/inventory/link gates. A matching build or empty test filter is
not a passing execution. Any failure remains recorded. No efficacy dataset,
pressure execution, network traffic generation or deployment is part of this
increment.

## Separate replay on the two-lockfile successor

The local [successor runner](../../../../scripts/ci/check_native_cell_successor.py)
records development observations for descendants of
`d9083dd15359da3abf3c2d81c0f2f01291aeaf38` with the original configuration
and fuzz trees and the exact Rust tree
`a60131473c1c9e2780703eec8b4c58e192b174ce`. This Rust revision changes the
persistent Cell provider socket option and adds a two-profile framing
and budget regression. See the [paired experiment](../../../../scripts/experiments/adapter_layout_v1/resident/README.md).
To replay the previous native tree, use the runner at
`d054fabd4c37fea9b3c47a66144fb6b6fcec627b` on that commit. Prior test
results do not qualify the changed source. The [historical runner](../../../../scripts/ci/qualify_native_cell_task_computation_dev_v1.py)
retains its original source epoch, lock and CI scope. Its test names and
result checks are reused, with digests pinned by the new runner.

Run from a clean, complete Linux checkout containing the ancestor. Supply a
separately recorded expected commit and two new disjoint absolute paths
outside the checkout. Use Rust 1.95.0 and the existing pinned provider
environment for strict all-feature Clippy. Keep bytecode and build output
outside tracked source.

```sh
export PYTHONDONTWRITEBYTECODE=1 CARGO_BUILD_JOBS=2 CARGO_INCREMENTAL=0
export RUST_TEST_THREADS=1 CARGO_TERM_COLOR=never RUSTUP_TOOLCHAIN=1.95.0
python3 -B scripts/ci/check_native_cell_successor.py \
  --expected "$TRNM_EXPECTED_SOURCE_SHA" --out "$OBSERVATIONS" --target "$BUILD"
```

Both lockfiles are pinned. The locked workspace metadata must have 26 members
and 182 resolved packages. The separate fuzz graph must have one member and
153 resolved packages. The runner compares resolved and package identities
within each graph. Package counts alone cannot qualify another source.

The original byte-level source verifier runs before and after each command.
Partial trees are refused. The runner retains command intents, logs, results,
and an overall REPORT.json. Acceptance requires exact success identities
for 10 bridge, 12 funding, 12 Cell and four Task cases, a separate compile-fail
result, the original vector bytes, formatting, full-workspace Clippy, repository
and inventory checks. It runs no hosted workflow, public service campaign,
model training or payment. A failed or partial run supplies no qualification.
