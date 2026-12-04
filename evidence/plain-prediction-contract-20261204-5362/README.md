# Plain paired prediction contract audit — 2026-12-04

## Scope and observed base

The working source is commit `c57031678aee09fb04493fda049d67258f8588cf`
(PR #1067), not `main`. GitHub readback on 2026-12-04 observed main at
`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`, last committed 2026-11-15.
The separate timing continuation #1066 is not merged into this source. This
change continues #1067 and does not replace that sibling work.

The complete tracked-path inventory at this base contains 42,643 paths,
1,853 Rust paths, 1,905 Python paths, 41 workflow paths and 26 declared Cargo
packages. All manifest ownership and project-boundary checks passed. Semantic
inspection concentrated on paired evaluation, source/runtime identity,
learning completion and business joins, research admission, withdrawal
binding and actual consensus status. These counts describe an inventory;
they are not a claim that every source line or all 26 packages were retested.

## Reproduced acceptance error

Circuit rows already check their retained node tokens, generation limits,
dataflow and frozen routing. Plain paired rows reached the same aggregate
and publication checks without validating their model runtime statements.
The ordinary paid archive's actual legacy rows contain explicit input/output
counts, generation cap, message protocol, stop flags, elapsed time and the
external-effect flag. These fields are not nullable measurements in those rows.

Seven regression methods against the unchanged source produced 28 failing
subcases: contradictory statements were accepted after row and END hashes were
recomputed. They covered external effects (`true`, numeric zero or null), a
changed generation cap or message protocol, invalid/excess token counts,
contradictory EOS/limit flags and negative/boolean/null elapsed times. These
are altered research archives with no newly signed payment or model execution.
The original source is never relabelled as passing.

## Repair and evidence

The existing plain evaluation module now compares each prediction with its
own frozen model runtime before the common paired result is accepted. It
requires exact integer counts bounded by the original input and output caps,
exact configured generation and message protocol, false external effects,
boolean and internally consistent stop flags, and finite nonnegative time.
The live publication path already invokes the shared paired check, so the
same refusal precedes COST and DELIVERY. No default is substituted for a
missing observation.

Legacy archives do not preserve token arrays or independent EOS identity.
The new checks therefore verify declared field consistency and configuration;
they do not verify tokenization, decoding, physical execution, genuine users,
usefulness or payment authenticity. Existing development fees and all public
qualification fields remain unchanged. Neither a new signed domain nor a
stored schema is introduced.

Retained evidence:

- `before.log.gz`: 7 methods, 28 pre-repair failing subcases.
- `after.log.gz`: 73 related methods passed after the implementation repair.
- `development-suite.log.gz`: all 181 `test_dev_*.py` methods then present passed
  in 26.248 seconds, including original process-accounting controls.
- `publication.log.gz`: 7 publication methods passed after adding the explicit
  plain-runtime publication refusal. The added method rehashes a false plain
  scope and verifies that neither COST nor DELIVERY appears.
- `review-followup-before.log.gz`: two focused review methods reproduced four
  remaining contradictions (EOS with zero output and three mutually matching
  but unsupported protocol values).
- `review-followup-after.log.gz`: 23 plain/publishing methods passed after
  enforcing nonempty EOS output and the original two-protocol allowlist.
- `source-binding-controls.log.gz`: 18 unchanged current-source negative controls.
- `SOURCE.json`: exact source/log hashes, base identity and test scope.

The complete 181-method run includes an existing ResourceWarning from a
process-control case; it is retained in the original output, not suppressed.
The final test inventory has 184 methods. The 181-method run predates the
publication and two focused review additions; the final change was exercised
by the 23-method plain/publishing suite without repeating the full run.

The archive's `PUBLISHED_SOURCE.json` fixes the original Hepta source at
`0e10ee2a63eb0dd823373aefcf30219b2a1c8815`. Direct GitHub inspection of
`coding_sft.Predictor.predict` and `chat_protocol.generation_termination`
confirmed `output_tokens=len(produced)` and EOS membership in the generated
IDs, so an empty output cannot have observed EOS. `protocol_name` accepts only
`legacy_v1` and `native_chat_v2`, defaulting to legacy only when the key is
absent. Null is not a supported protocol. These original semantics justify the
review follow-up; no complete tokenizer replay is inferred.
No GPU allocation, training campaign, new native payment, remote release,
full Cargo rebuild or 24-hour experiment was run by this change.

## Remaining system findings

1. `config/consensus-mainline.json` still declares `runtime_implemented=false`,
   `work_profile_qualified=false`, `active_consensus_implementation=null`,
   `public_testnet_ready=false` and `release_ready=false`. Native controlled
   components and development payment do not establish a deployed public
   consensus or useful-learning reward system.
2. `cell_learning_business_join.py` requires the source and next-use actors to
   have the same principal, agent and cell, with a distinct run. Its report
   cannot establish independent cross-user A-to-B benefit. The local-use join
   explicitly leaves real training, current permission, independent consumer,
   complete cost, settlement and FinalUse acceptance unqualified.
3. `dev_loop_identity.py` binds the parent, candidate, exposure, router,
   evaluation, runtime, release and native consent digests. Its runtime closure
   flag remains false even for verified artifact manifests. Matching bytes
   provide a relation; they do not independently authenticate the operator or
   all loaded dependency/startup effects.
4. `qualified-task-lifecycle-v3.json` bounds demand metadata to 32 records and
   authenticates task/demand transitions. Its own remaining assumptions state
   that signed demand does not prove genuine demand, independent administration,
   global novelty or useful learning. A renewed lease cannot by itself make
   repeated output new work.
5. The V1 Hepta admission bounds its envelope to 4,096 bytes and referenced
   payload to 64 MiB. It binds artifact, parent, generation, withdrawal state,
   evaluation, scope, export permission and validity times. PQ V2 is a separate
   8,192-byte ML-DSA-65 envelope with at most 64 independently supplied authority
   pins. Neither version grants installation, replay or FinalUse authority.
6. Public historical and tiny Circuit captures are authored development
   observations. One future gain and one retention task are insufficient to
   establish independent generalization, cross-user transfer or emergent
   learned Circuit advantage. The end-to-end boundary still requires one exact
   model family and candidate through training, cold evaluation, adoption,
   independently authorized next use and retention.
7. Paid/worker CPU counters exclude surrounding validation, distribution and
   parts of initialization. Faster local editing cannot establish lower total
   cost until those omitted stages are measured under the same success target.
8. Main and the current stack are divergent, with sibling #1066/#1067 fixes.
   Passing source controls on this continuation does not qualify either sibling,
   main, a native hosted workflow or the complete public chain.

## Sources inspected

Paths are within the exact base tree unless stated otherwise:

- `config/consensus-mainline.json`
- `config/portability-inventory-v1.json`
- `config/pon/module-maturity-v1.json`
- `config/pon/model-family-v1.json`
- `config/pon/qualified-task-lifecycle-v3.json`
- `scripts/dev_circuit_evaluation.py`
- `scripts/dev_intake_evaluation.py`
- `scripts/dev_loop_identity.py`
- `scripts/dev_funded_owned_evaluation.py`
- `scripts/cell_learning_business_join.py`
- `scripts/cell_learning_local_use_join.py`
- `trillionnium/crates/trnm-research-protocol/src/state.rs`
- `trillionnium/crates/trnm-research-protocol/src/hepta_handoff.rs`
- `trillionnium/crates/trnm-research-protocol/src/hepta_handoff/pq.rs`

The main/source/PR observations are directly reviewable at
[main](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/main),
[base #1067](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1067),
and [sibling #1066](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1066).
