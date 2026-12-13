# Frozen Worker oracle with an independently bound candidate

The hosted child-owner comparisons execute immutable original commit `906e6320803fc3218f0f3b87de4d1c714873b2c4`, Rust tree `738781c06b435f19267409b39bbda6eefcc90ca3`. Original parser/test SHA256 checks remain unchanged. The default preparation entry still requires that historical workspace and refuses the changed current workspace.

The explicit hosted entry accepts an exact expected candidate commit. The original complete source verifier checks its clean committed bytes, modes, index, history and HEAD before and after original-body restoration. The [review](review.json) enumerates every changed Rust path with exact before/after mode, Git blob, byte count and SHA256. Unknown clean changes and wrong hashes are refused. Existing approved import splices are reversed and all original business/test bodies are compared with the immutable original. Updating the review cannot admit a changed original body or an unlisted Worker source addition.

After these checks the receipt probe extracts the old workspace and applies the existing test-only observer overlays. Reports preserve both candidate identity and immutable execution oracle. This does not qualify the complete current native Worker or the whole chain.

## Update an explicitly reviewed candidate

The [generator](../../tests/worker_frozen_original.py) accepts one exact Rust tree. Stage the intended Rust changes, obtain their subtree from the staged Git tree, generate the review and review its entire before/after inventory. The review is outside the Rust subtree and creates no circular hash.

```sh
bash scripts/project-preflight.sh
staged_tree=$(git write-tree)
rust_tree=$(git rev-parse "$staged_tree:trillionnium")
python3 -B -m hia.tests.worker_frozen_original --rust-tree "$rust_tree" \
  > hia/qualification/worker-frozen-oracle-binding-20261212/review.json
```

Generation records identities and makes no acceptance claim. The final clean commit must pass source verification, strict restoration controls and actual diagnostics. Native integrations retain their independent complete runtime qualifications.

## Source-boundary controls

The [real-Git tests](../../tests/test_worker_frozen_original.py) cover exact reviewed preparation, default refusal, a wrong HEAD, unstaged/staged edits, unreviewed clean native changes, wrong per-file hashes, attempted original-body or unlisted-source admission, hidden index flags and original-pin substitution. Disposable repositories share existing Git objects read-only. They execute the actual checks and make no native-runtime claim.

```sh
python3 -B -m unittest -v hia.tests.test_worker_frozen_original
```

The three hosted job families fetch and verify the immutable original explicitly. Replay, its downstream lockstep/attempt comparisons, composed flush and normal-flush shadow pass the exact candidate HEAD to the explicit entry. Existing selectors, deadlines, branch restrictions and required hosted-runner checks remain intact.

## Recorded scoped qualification

The [2fd qualification and parent raw archives](../worker-log-append-2fdac8d-20261212/README.md)
retain exact 8fb source fences, all 13 candidate boundary controls, all 43
original source controls and the actual local original-owner replay PASS.
The first invalid module invocation of the source test script remains a
separate import failure. The later run uses its unchanged original entry.
Ordinary-host composed/shadow checks retain their required-host NOT_QUALIFIED
results; the original hosted workflow remains pending in the recorded snapshot.
At 2fd the complete 28-path review and original-body restoration pass all 13
controls again. Its independent complete native Log Worker gate is recorded
separately. The immutable oracle, original main/test pins and default refusal
remain unchanged.

## Separate unresolved workspace bindings

This scoped repair leaves these active historical-workspace families for separate review and complete differential qualification:

- `hia/platform/auth_delta_candidate/build.py`
- `hia/tests/cell_host_research_frame_held_link.py`
- `hia/tests/history_inline_record_original.py`
- `hia/tests/history_page_fold_original.py`
- `hia/tests/test_cell_model_artifact.py`
- `hia/tests/test_cell_runtime_files_plan.py`
- `hia/tests/test_cell_runtime_files_root.py`
- `hia/tests/test_cell_trained_ctrx_model_held_forward.py`
- `hia/tests/test_checkpoint_tile_policy_value.py`
- `hia/tests/test_checkpoint_tile_quantize.py`
- `hia/tests/test_da_cell_adoption_transition.py`
- `hia/tests/test_da_cell_resident_task_usage.py`
- `hia/tests/test_da_cell_sealed_member_copy.py`
- `hia/tests/test_da_cell_selected_cold_guard.py`
- `hia/tests/test_m15_protected_owner_binding.py`
- `hia/tests/test_node_history_native_delta_row.py`
- `hia/tests/test_original_workspace_binding.py`
- `hia/tests/test_research_hepta_artifact_value.py`
- The default `hia/tests/worker_adapter_tx_receipt_probe.py` entry.

Historical qualification scripts remain unchanged. Dynamic before/after tree observations in task-state recovery and release-current qualification are not automatically treated as fixed-pin failures. No unresolved or unexecuted guard is reported as passing; all nine global retirement gates remain open.
