# Circuit dataflow archive readback

Parent: `98a5b3d09ce9c55619c05ae6e72670803c33e16e` (PR #1058), tree
`0bb8904c960c25c3b7eda719f6a6138eac040259`.

## Finding

The parent recomputed Circuit call/token totals from the node inventory, but an
outer scored prediction could disagree with its last Cell answer. A caller could
also substitute the answer relay or the first-node input summary while retaining
consistent work counters. Rehashing a modified cold row and its END receipt did
not close that relation: the original paired-performance reader still accepted
the contradictory generations and scored answer.

The original evaluator contract is pinned to Hepta commit
`e088eb8cded407557b7b22abbe4f7fabe72ef4a4`,
`scripts/cell_experiments/online_v4/circuit_bundle.py`, SHA-256
`8db728268d5c7d965fee200b72d1b8d99f1641756c5ce8ddc35dc25e7d787d33`.
Its source hash agrees exactly with the original capture's SOURCE.json. The
`_request` function relays the first Cell's generated answer only when the graph
has an answer edge. `_prediction` copies generation output from the last Cell and
six original-input fields from the first Cell. `check_prediction` requires these
relations in the producer; the Chain archive reader now independently binds them.

## Change

The reader checks the original two-slot profile, initial messages, each node's
input and rendered-text digests, exact answer relay and frozen relay byte cap.
It reconstructs the full outer prediction using the producer's first/last field
selection. The paired reader also binds the first request to the frozen task and
the row's input-token digest to the first Cell. Original duplicate-task/input
checks retain their order and assertions. The reader does not import or execute
archived evaluator code.

## Actual controls

Ten added test methods contain nineteen negative subcases and one positive
synthetic disconnected-graph control. Loading the unchanged parent module with
these tests produces nineteen expected assertion failures and no unexpected
errors. The disconnected positive passes. See [parent log](parent-regressions.log).

The changed source passes all 65 tests across the Circuit, intake, payment and
loop-identity modules in 0.549 seconds, with no skips. The retained original
Circuit, plain-paired and historical captures remain unchanged and readable.
See [control log](changed-source-controls.log) and [exact hashes](RESULT.json).

The intermediate changes had two test-order/control-design failures, retained in
RESULT.json: one new earlier refusal preempted the original duplicate-input
message, then a one-arm mutation reached an existing paired-input rejection. The
check order was restored and the token-identity control now mutates both arms.
No original assertion or evidence was weakened or replaced.

## Qualification boundary

This patch checks consistency of retained records. It grants no execution,
identity, payment, consensus or useful-learning authority. The negative archives
are rehashed synthetic controls, not newly signed native transactions. The
positive disconnected control is an in-memory structural fixture, not a new
model evaluation. Tokenizer decoding and frozen-router decision replay remain
outside this readback. No model training, model inference, native build, funded
execution or production activation was performed for these controls. Existing
Chain CI failures and unmerged branch lineage remain open.
