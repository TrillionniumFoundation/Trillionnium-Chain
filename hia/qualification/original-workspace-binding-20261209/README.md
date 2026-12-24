# Reviewed original Rust workspace binding

The seven live differential fixtures now bind the reviewed Rust tree
`738781c06b435f19267409b39bbda6eefcc90ca3`. The previous tree
`07aa0e024e9133f8ea152e0d868e5995ba3a8660` predates the optional native ingress
owner. [The complete delta](tree-delta.json) contains eight Node ingress and
inventory paths; Cargo.lock, the workspace manifest and every other crate are
unchanged. [The review](review.json) preserves the initial review and its then
pending execution status. Subsequent execution is recorded separately below.

All seven affected complete original/native modules passed. Three transitive
Cell fixture modules and CHB1's existing local static-link mode also passed.
The existing original compiler, Cargo graph, feature selection and internal
timeouts were retained. CHB1's hosted receiver was **not executed** here.

| Exact retained report | Observation |
| --- | --- |
| [Value lane v1](frozen-binding-value-v1/report.json) | Six unchanged differential modules passed; the new regression fixture had three clone errors, so the overall report remains FAIL. |
| [Fixture lane v1](frozen-binding-fixtures-v1/report.json) | Adoption, residency, sealed-member, selected-cold and local CHB1 static-link modules passed. |
| [Regression v2](frozen-binding-regression-v2/report.json) | All five source-boundary methods passed after fixing isolated Git fixture creation. The final eight source hashes are recorded. |

The initial isolated `git clone --shared` attempted to read an unrelated missing
promisor-history blob. The revised regression uses the existing read-only Git
object store and an independently created real commit containing the exact
reviewed Rust subtree. It still tests actual unstaged, staged and clean committed
source changes. It neither consults the network nor relaxes the source guard.
The original clone failures and successful per-stage stdout/stderr are retained
byte for byte; each report records their lengths and SHA-256 values.

[The five regression methods](../../tests/test_original_workspace_binding.py)
also require the old pin to fail before creating fixture output, prepare all five
original fixture families from the current tree, and retain the independent
source/body/lock guards. This finite repair is not a new original Rust build
profile, hosted receiver result, package retirement or whole-chain acceptance.
