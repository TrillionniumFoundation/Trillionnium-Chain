# Publication binding review for the Legacy successor candidate

## Status

This is a read-only review of exact parent `9c1d9e310caf7ce859b374965f4debcd83d78938`. No configuration, reader, workflow, historical pin, qualification flag or development plan has been edited. The two tested Rust files remain `895a4a41f365496b2b9ff19f78702894208407fc` and `3fb919ec4e391220a44138c013b56923f0158f4e`.

The source/evidence payload is fixed, but the additional current-binding changes described below require review and preparation before publication. The predicted old-pin refusals below are deductions from actual reader code and current bytes, not newly executed test failures. No extra training, timing experiment or pressure run was performed.

The 309,539-byte component evidence archive remains unchanged at SHA256 `1a218c087448ca303860918572f34007f03099526548fbdf24d08ac1aa3efd0f`. Its two-file source scope records the component experiments that actually ran. A later commit containing the reviewed metadata and documentation has a new source identity and must receive its own original CI checks; the component archive must not be rewritten to imply that it tested that later complete commit.

## Parent and pull-request identities

The current GitHub read of #1035 returned OPEN, draft, unmerged:

- Head ref: `fix/chain-semantic-receipt-bindings-20261129-c157`.
- Head SHA: `9c1d9e310caf7ce859b374965f4debcd83d78938`.
- #1035 base ref: `fix/chain-development-payment-bindings-20261129-255f`.
- #1035 base SHA: `86a222a1934da230228b06388020ac9535e87c7a`.
- Head tree: `ae7a7d3148f32920c6b9e470925b0c0b364b4863`.

The new commit's parent is the exact #1035 head. A narrow stacked PR can target that head branch. Targeting #1035's own base branch instead would also include #1035's semantic-receipt changes in the new PR diff; these two base choices must not be conflated. Recheck the selected live base ref before publishing. No merge ref is substituted for the exact parent.

## Introduced source identity change

The original `store.rs` is 394,623 bytes with SHA256 `9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820`. The reviewed candidate is 394,856 bytes with SHA256 `0ea5d0a0029c1c687f2a5c40f1f6cdb4cfd8d66c8d68cbc917eaf7beed8ab4c2`.

The independently reviewed production delta changes reuse of optional commitment arithmetic. It does not add a hash domain, change a signed statement, alter a route or owner, enlarge a runtime limit, or qualify an unknown bound. Therefore the needed metadata work follows the existing current-source identity mechanisms, preserving the existing semantic, historical and qualification fields.

`proposed-current-binding-identities.json` records exact proposed hashes for six current manifests. Its calculation first verified that parsing and serializing every original manifest with its existing indentation reproduces the original bytes. It then changed only the selected source SHA/byte count and derived current identity fields in memory, and verified that all other fields remain equal. The proposed files have not been written over repository files or passed their consumer controls.

## Exact consumers and minimal change scope

All paths below are relative to the repository. They are current correspondence records, except where explicitly identified as retained history.

| Current record | Exact consumer | Minimal proposed synchronization |
| --- | --- | --- |
| `config/pon/pq128-source-correspondence-current-v2.json` | `scripts/ci/pq_lifetime_current_v2.py:inspect`, particularly the raw map hash, canonical source-map hash and actual-file checks | Change only the `store.rs` entry in `current_source_files_sha256`; derive `current_source_snapshot_sha256`; update the reader's `EXPECTED_MAP_SHA256` and `EXPECTED_CURRENT_FILES_SHA256`. Preserve the 21-path set, frozen model, original V1 source lock, limits and false/null fields. |
| `config/pon/pq128-lifetime-composition-current-v3.json` | `scripts/ci/pq_lifetime_composition.py:default_manifest`, `validate_manifest`, `inspect` | Follow the preceding current correspondence's raw-file SHA and canonical source-map SHA in `current_lifetime_correspondence` and the reader's `CURRENT_CORRESPONDENCE`. Preserve original frozen composition, root input, 21 + 46 - 1 = 66 source union, experiment and unknown bounds. |
| `config/pon/pq-authority-effects-v1.json` | `scripts/ci/pq_authority_effect_register.py:source_lock_digest`, `validate_manifest`, `inspect` | Change only the current `source_files_sha256[store.rs]`; derive the canonical revision-plus-files lock; update `REVIEWED_SOURCE_LOCK_SHA256`. Preserve seven routes, 44 paths and all effects/qualification predicates. |
| Authority register independent current assertion | `scripts/ci/test_pq_authority_effect_register.py:test_real_locked_files_have_exact_scopes_and_never_qualify` | Update its literal expected current lock to the reviewed derived lock. Keep the assertion, every source/refusal test, route count, scopes and historical values. |
| `config/pon/hash-use-contract-v1.json` | `scripts/ci/hash_use_contract.py:validate_manifest`, `inspect` | Change only `source_files[store.rs].bytes` and `.sha256`; update `REVIEWED_SOURCE_MAP_SHA256`. Keep `REVIEWED_SEMANTICS_SHA256`, all 31 paths, 19 uses, games, encodings, bounds, scopes and qualification predicates unchanged. No test literal needs rebinding. |
| `config/pon/w1-lifetime-current-source-v2.json` | `scripts/w1_lifetime_current_observation.py:load`, `report` | Change only the selected store row's `bytes` and `current_sha256`; update `CONTRACT_SHA256`. Keep `historical_sha256`, the exact historical reader and its SHA, 20 selected paths, eight changed-path identities, revision anchors, original arithmetic and qualification fields. |
| W1 lifetime independent current assertion | `scripts/ci/test_w1_lifetime_current_observation.py:test_only_the_reviewed_store_source_delta_is_present` | Update only the literal expected current store SHA. Keep the exact historical SHA, roster, source-base assertions and all refusal controls. |
| `config/pon/joint-consensus-qualification-v1.json` | `formal/pon-nakamoto-v1/joint_consensus_qualification.py:inspect`, canonical `source_sha256` check | Change only its current store SHA and reader `REVIEWED_SOURCE_MAP_SHA256`. Keep 23 paths, 17 native semantics, 13 obligations, all unknown parameters, six-successor semantics and HOLD/false/null values. Existing test expectations derive current values without a separate stale literal. |
| `.github/workflows/pon-recent-batch-acceptance.yml`, original line 81 | The workflow's exact `test "$(git hash-object .../store.rs)" = ...` and `scripts/ci/check_ci_contract.py:check_inline_source_pins` | Change only that current expected Git blob from `7942a89b...` to `895a4a41...`. Keep the original hash-object check, all other source pins, test selectors, runtime budgets and workflow behavior. |
| `config/pon/pq-corpus-current-source-v2.json` | `scripts/ci/pq_corpus_current_v2.py:inspect` | After all reviewed bytes are fixed, update affected current replacement entries, add exactly the four already-frozen paths listed below to `replacements`, derive `current_git_blob_map_sha256`, then update the reader's `EXPECTED_REPLACEMENT_PATHS`, `EXPECTED_MAP_SHA256`, and `EXPECTED_CURRENT_BLOBS_SHA256`. Do not edit the frozen V1 corpus or original frozen readers. |

The original `repository-truth` entry in `scripts/ci/ci_job.sh` directly executes the PQ current, authority, W1 lifetime, hash-use and joint readers and their tests. Original current corpus workflows execute the separately bounded current-correspondence reader. Thus stale current identities are publication blockers rather than optional documentation details.

The two independent expected literals are deliberately kept as concrete reviewed values. Replacing them with values imported from the implementation would weaken their existing independence and is not proposed.

## Reviewed derived identities

Full values and old identities are in `proposed-current-binding-identities.json`.

| Current identity | Proposed value |
| --- | --- |
| PQ 21-file canonical source map | `773c7198798709fd70ac76310b4dbfbd4145e49f9d970f950d1436e1127326af` |
| PQ current correspondence file SHA256 | `92457691050b3bb5f041b0dc47fb2b1462d8ae4016e082ec0205679da63343ef` |
| Joint 23-file canonical source map | `18df2b64b0a89ae90e6be0d1317be70db6a4bc07fc7a07ba8a3452af5260cab7` |
| Authority revision-plus-44-file lock | `54ca733ef10895c6125d402904418cd90283fd86de49d4b70132d85f6d617f37` |
| Hash-use 31-file canonical source map | `4a76e03bd6493ccd78e85bc86e04a38f455f99edddf81415b261c9d5e8a81061` |
| W1 current lifetime contract file SHA256 | `1cab81227239ef7a11b0f7fbe6dc72734e24537b8a2132f3a913f24df1d261f7` |
| PQ current composition file SHA256 | `dbf88dde4be83c2be4c9ea5059a45e71ecc8af947ea7c32ddbe19b4307d795fa` |

The final current-corpus map digest cannot be fixed before the reviewed reader, workflow and documentation bytes are fixed. It is intentionally not guessed or populated with a placeholder.

## Current overlay and native inventory

The existing frozen corpus has 2,613 pinned paths. The current overlay has 53 replacements and 34 additions, yielding 2,647 declared current paths. These four paths already exist in the frozen corpus but have no existing replacement entry:

1. `.github/workflows/pon-recent-batch-acceptance.yml` — original frozen blob `217249fb98ba5169984414e06f4c8d7658a35faf`.
2. `scripts/ci/test_w1_lifetime_current_observation.py` — original frozen blob `3f465c161e90cf5793c5df4f5a7655e709fbc69c`.
3. `trillionnium/crates/trnm-pon-node/src/store.rs` — original frozen blob `7942a89b4395834183741df95a43872fa4db002c`.
4. `trillionnium/crates/trnm-pon-node/src/store/historical_commitment_tests.rs` — original frozen blob `a4a7f64b1d6dcb64ab14d7165121e9514a2d8ad4`.

The proposed current replacement set becomes 57. The 2,613 frozen identities, 34 additions and 2,647-path union remain unchanged. All other affected current manifests/readers and the two existing documents already have replacement entries. New review reports and the evidence archive do not become new declared native sources merely by being published; the exact committed-source CI recorder still binds their actual repository tree.

`scripts/refresh_distributed_source_inventory.py:render` generates a roster of `include_bytes!` paths, not literal source hashes. The actual generated file has 1,767 unique entries and already contains both modified Rust files. No new native/configuration path is proposed. Therefore the generated Rust inventory text needs no change, although compiled consumers naturally embed the new bytes. Running the original `--check` on a complete checkout remains appropriate; changing the generator or deleting missing paths from a sparse checkout is not.

The portability inventory still has 26 packages and places `trnm-pon-node` in M15. There is no new package, owner or dependency edge, so `config/portability-inventory-v1.json` needs no edit.

## Workflow coverage and retained older records

All 40 active `.github/workflows/*.yml` files at exact parent were fetched and inspected. The recent-batch workflow is the only one with a literal hash pin to the original `store.rs` blob. Other store references are path filters or source-structure checks. The required four-second ARM64 workflow needs no timing, resource, selector or guard modification.

`check_inline_source_pins` computes each current source's actual Git blob and checks the retained literal. Its documentation explicitly requires a reviewed source edit to update that literal instead of skipping the guard. Neither it nor `test_ci_contract.py` contains the old `7942a89b...` value; the generic positive/negative controls can stay unchanged. The existing recent-batch suite-count check operates on its original specific module and is not a global count of the new historical-commitment tests.

The name `w1-qrom-current-source-observation-v1.json` must not be treated as authorization to rebind it. Its own reader pins reviewed source `0101b0ce76239832e0b2d19d0fd3f07e40fabeb4` and a 382,866-byte store with SHA256 `108621f3...`; even the unmodified parent9c store already differs. Its tests copy the current checkout and retain that older observation contract. Neither the 40 workflow text scan nor the required repository-truth/current-corpus roster directly calls that older observation runner. This is not a complete transitive execution-graph claim. Any existing older-contract failure must be reported separately; this candidate must not erase it by a broad replacement.

The same preservation applies to `pq128-source-lock-v1.json`, `pq-cross-branch-corpus-v1.json`, old reports, historical fixture source pins and recorded source revisions. The authority register's retained `source_revision` is explicitly documented as a historical review anchor, not a claim that all later current bytes existed at that commit. No anchor is relabeled as the new candidate's execution identity.

## Sole plan and authority documentation

`AGENTS.md` names `docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md` as the sole plan. It does not contain a mechanical instruction to rewrite that file after every Rust edit. Original `project_boundary.py` checks repository/module/dependency boundaries; `check_canonical_development_plan.sh` runs the existing repository/reference controls rather than inventing a new plan format.

For this publication, a short new entry in the sole plan is appropriate: record the narrow reuse change, exact component identities, actual failures and corrected fixture, 27 distinct local passes, the persistent local UNQUALIFIED warning and the still-open original ARM64 confirmation gate. Preserve the complete previous plan. Do not add an alternate development plan or replace old failed observations.

The authority document currently states the preceding current revision-plus-files lock at its front. Add a new narrow reviewed-binding entry with the new store bytes/lock and the unchanged seven routes/44 paths/HOLD flags; preserve its earlier dated observations. The old prose and hashes are history, not global find/replace targets. Both document paths already participate in the current overlay.

With those two documentation entries, the proposed closure is 21 repository paths: two Rust sources; six current configuration manifests; six corresponding readers; two current positive-assertion literals; one workflow literal; two existing documents; and the current-corpus map plus its reader. This count excludes newly published evidence artifacts. The metadata/documentation edits have not yet been applied.

## Remaining preparation and acceptance

After review, prepare the exact listed metadata fields and documentation, then derive the final overlay only from those fixed bytes. Compare all non-source semantic and qualification fields, the frozen files, path counts, limits and existing negative assertions before and after. Execute the affected existing readers and original control suites, including current-map mutation/refusal checks and the unchanged inline-source guard. Preserve any actual source-fixture or consumer failure rather than treating this static review as a pass.

Only then publish the complete candidate through the required ProfHepta/HeptaRuntime channel and let the unchanged original pull-request gates run on the new exact commit. The new node component source bytes can remain fixed while the publication metadata is prepared, but earlier component logs do not automatically attest the complete new committed tree.
