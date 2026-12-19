# Native HIA CI initialization — v3 complete current-caller patch

Fixed source: `TrillionniumFoundation/Trillionnium-Chain@87fdbf870398c75ec85f081c39865ad70b335560`.

The v3 patch covers all **confirmed current omissions** in this fixed-source audit. Of the 10 relevant workflows / 13 job definitions, three workflows already initialize the component compiler and seven now receive the same existing initialization. This is a source-wiring closure, not successful native execution or ARM64 qualification.

## Audit patch identity

- Against clean fixed source: `ci_native_environment_v3.patch`.
- If v2 has already been applied: `ci_native_environment_v2_to_v3.patch`.
- Do not apply both.

Full patch SHA-256: `c98473fde375f5544b32424af6a25812602666fc6f0824df8c542077428e1fde`.

Incremental patch SHA-256: `0252c5455b924a70dd9a9f95627c586bf1df8ee5dc4af1bdac49cecbe3346cba`.

The complete patch modifies **7 workflow files**, adding **10 steps / 162 lines** and deleting **0 original lines**. The previously reviewed v2 versions of required-baseline and recent-batch are preserved byte-for-byte. The incremental patch adds five steps / 81 lines in five files.

## Five newly completed current callers

| Workflow / job | Insert immediately before | Fresh checkout prefix | Receipt parent |
|---|---|---|---|
| cpq1-full-content / native-components | Validate exact-source content implementations | `cpq1-native-components` | `$RUNNER_TEMP/cpq1-full-content-provider` |
| pon-baseline-diagnostic-readback / native-boundary | Execute strict native all-target Clippy before long campaigns | `native-boundary` | `$TRNM_CI_RECEIPT_DIR` |
| pon-branch-encoding-acceptance / branch | Check complete native target lint without allowances | `branch-native-lint` | `$OUT` |
| pon-pq-system-continuation / native | Record compiler, exact locked graph and formatting | `pq-system-native` | `$PQ_OUT` |
| pon-w1-work-security / legal-factorial | Run strict native lint for all affected owners | `w1-legal-factorial` | `$OUT` |

Each uses the existing `prepare_hia_component_environment.py` command and fixed source/actual compiler verification. All ten inserted run blocks are byte-identical to the already existing original-workspace bootstrap after substituting only the runtime source prefix and receipt path. No new helper implementation, backend fallback, compiler digest, toolchain source, qualification claim or timeout is introduced.

CPQ1 creates its main validation output directory inside the same existing shell step that defines the recording function and runs its tests. The new bootstrap therefore records under the already created and already uploaded provider directory; it does not pre-create the main validation directory or change/split that original shell step. The helper output directory remains fresh, outside both source trees, under RUNNER_TEMP. On an unsupported ARM runner, prerequisite recovery can fail before this combined validation step; the original test commands and ARM job remain present and the lane fails rather than claiming completion.

The diagnostic workflow deliberately runs Clippy after a formatter failure when source/tool/provider prerequisites succeeded. The new bootstrap uses exactly that existing condition:

```yaml
if: ${{ !cancelled() && steps.source.outcome == 'success' && steps.tools.outcome == 'success' && steps.pq_provider.outcome == 'success' }}
```

This is only the new step's eligibility. No original diagnostic condition changes. It prevents GitHub's implicit success-only step rule from incorrectly omitting required initialization in the workflow's existing failure-observation path. Initialization failures remain failures; the original later diagnostic stages keep their existing conditions.

## Total caller coverage

| Workflow | Relevant job definitions | Initialization after v3 | Architecture boundary |
|---|---|---|---|
| trnm-required-baseline.yml | protocol-contract; rust-baseline-shards; prospective-rust-shards; prospective-merge(protocol-contract) | Added, including both runtime/quality shards and both source identities | x86_64 |
| pon-recent-batch-acceptance.yml | recent | Added before final native Clippy, after default paid TCP checks | x86_64 + ARM retained |
| cpq1-full-content.yml | native-components | Added before existing combined validation step | x86_64 + ARM retained |
| pon-baseline-diagnostic-readback.yml | native-boundary | Added with existing Clippy eligibility | x86_64 + ARM retained |
| pon-branch-encoding-acceptance.yml | branch | Added before final Node all-feature Clippy | x86_64 + ARM retained |
| pon-pq-system-continuation.yml | native | Added before first Node all-feature build; inherited by later registry/test/lint steps | x86_64 + ARM retained |
| pon-w1-work-security.yml | legal-factorial | Added before strict Node lint; earlier default-feature native controls remain earlier | x86_64 + ARM retained |
| pon-throughput-evidence.yml | native-components | Already present; unchanged | x86_64 |
| pon-original-workspace-large-state-cpu.yml | original-workspace-state-and-exit | Already present; unchanged | x86_64 + ARM retained |
| pon-legacy-reorg-cost-20261104.yml | controls | Already present; unchanged | **ARM-only job still unsupported by this pinned compiler/target** |

The coverage script verifies that each of these 13 job definitions has exactly one component initialization before its relevant native caller. It distinguishes Node/settlement/boundary or whole-workspace all-feature calls from unrelated package-specific all-feature commands. In particular, branch-encoding's earlier protocol-only all-feature Clippy does not require this HIA boundary and does not cause premature placement of the helper.

The Rust shard fan-in jobs do not compile. Default workspace builds also do not activate the HIA generation boundary solely because the 29th member is present: Node, settlement and generation-boundary all have empty default feature sets, and build.rs returns when native is absent. The patch leaves these original command sets unchanged.

## Preserved historical and security boundaries

- All original features, runner/source matrices, timeouts, conditions, command arguments, source-identity checks and command ordering are unchanged.
- Historical hashes asserted inside these current workflows are unchanged. Those checks may still expose independent source mismatches; this patch does not refresh their expected values.
- The 15 historical exact-input workflows / 16 jobs previously identified are unchanged. No 28-member qualification is relabeled as a 29-member qualification.
- `hia_exact_ci_inputs.py`, `hia_exact_ci_inputs_v32.py`, graph adapters, expected lock hashes, independent original sources and all compiler/helper code are unchanged.
- No ARM runner is removed, excluded or permitted to pass with `continue-on-error`.
- The locked E3/compiler target and generation-boundary build.rs remain x86_64 Linux GNU only. A supplied environment does not qualify ARM. ARM native execution remains **unqualified**.

## Verification actually completed

1. All 68 original workflow byte streams were rechecked against the fixed-commit Git blob IDs; all 29 workspace Cargo manifests had been obtained and verified for the feature-path audit.
2. All seven modified YAML documents parse with duplicate-key rejection.
3. All ten added run blocks pass `bash -n`.
4. All ten added run blocks match the existing original-workspace helper block after only runtime-path substitution.
5. Removing exactly the added steps reproduces all seven original files **byte-for-byte**. Removing the new parsed steps also restores the complete original YAML structures, including every job, matrix, timeout and old step.
6. Full patch application check passes against the exact-source snapshot. Incremental application check passes against a snapshot containing the reviewed v2 files and the five unchanged original files. Reverse full-patch check passes against v3.
7. The existing helper's **11 control tests pass** in the v3 temporary candidate. They are synthetic file/receipt/failure/export guards; they do not execute native E3 recovery.
8. The total coverage report has no remaining **confirmed current missing-initialization** caller in the audited set. This statement excludes the separately preserved historical qualification migrations and does not assert CI green.

Native E3 recovery, native Cargo builds and hosted CI have **not** been executed by this child agent. The parent should apply the patch in the isolated complete worktree and carry out the actual supported-target run. This artifact does not claim those runtime blockers are closed.

Evidence files:

- `ci_native_environment_v3_review.json`: byte/YAML/shell/helper/apply checks and every candidate digest.
- `ci_native_environment_v3_helper_controls.txt`: real output of the 11 existing helper controls.
- `ci_native_call_coverage_v3.json`: all 68 workflow rows, all 13 relevant job definitions, and preserved historical/versioned input mappings.
- `ci_workflow_manifest.json`: fixed-source workflow blob IDs.

This record preserves the completed scratch review before publication. Application, exact-commit checks and remote CI are separate observations.
