# HIA source inverse compatibility

## Actual finding

Parent808 `store.rs` is 397031 bytes, SHA-256 `637993f5af7b625d754c207eda5000ed230d526bb09a5f13485c5329a9ca6073`. Its valid historical route starts with the directory-sync inverse, then the frozen cleanup/initialization readers. A direct cleanup inverse call already refuses parent808; the two errors in the direct six-case cleanup source suite must not be attributed to the new epoch fix.

The four-line epoch update is 397314 bytes, SHA-256 `c92f8d986ea65f2e193213b8faeb24fd4939d17876e42b09bef2d63a6da45aa6`. The actual existing directory-sync inverse refuses it with `current directory sync store identity differs`. Exact original/current probes and the direct suite logs are retained in `source_inverse_probe.json` and `cleanup_original_candidate.*`.

## Applied additive control

After review and preflight PASS, three new files were applied:

- `hia/platform/node_directory_sync_v1/active_read_epoch_original.py`
- `hia/platform/node_directory_sync_v1/active_read_epoch_inverse.json`
- `hia/tests/test_active_read_epoch_original.py`

The adapter accepts only the exact new complete source, verifies the complete inverse contract, replaces two explicit unique byte regions, and requires the restored whole file to equal parent808. It does not normalize arbitrary text, accept the old parent as the new version, or change a historical validator.

The full inverse chain was actually executed:

| Stage | Bytes | SHA-256 |
|---|---:|---|
| Current epoch candidate | 397314 | `c92f8d986ea65f2e193213b8faeb24fd4939d17876e42b09bef2d63a6da45aa6` |
| New inverse result: parent808 | 397031 | `637993f5af7b625d754c207eda5000ed230d526bb09a5f13485c5329a9ca6073` |
| Original directory-sync result | 397038 | `e329bb588b7b95c162fa58b501d2321ec96afa56647fcc6997ed6b61ca9d86a0` |
| Original cleanup result | 396773 | `1b267993f47cb86496d3d222d0f486c67208f760784a347913821ba1b8b7cd9d` |
| Original initialization result | 394623 | `9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820` |

Ten historical files remain byte-exact, including the requested cleanup `store_original.py`, `store_inverse.json`, `qualification_common.py`, and `install_publication.py`. No historical hash, manifest or original test list was changed.

## Real source validation

```bash
python3 -B -m unittest -v hia.tests.test_active_read_epoch_original
```

**4/4 PASS**, 0.283 seconds reported by unittest. Submitted tests fix ROOT and ADAPTER to their own repository; no environment override can redirect them. Both earlier override variable names were deliberately assigned nonexistent paths during the run, and the local-source tests still passed. Source identities before and after match.

Controls reject mutation of outer source, original init tests, either new region, partial inverse, old parent, duplicate/extra bytes, and inverse-contract mutation. The frozen complete reader runs in a fresh Python process with its real helper modules; no validator function or constant is replaced. All qualification/activation fields remain false.

`git diff --check` returned 0. Added files have no trailing whitespace and their no-index checks emit no whitespace diagnostics. The fixed-root patch is `../../../hia_epoch_compat_candidate/epoch_outer_fixed_root_integrated.patch`. Actual logs/receipt: `epoch_outer_integrated.*`. The earlier standalone run `epoch_outer_candidate.*` is retained separately and is not four additional unique tests.

## Remaining integration boundaries

Current qualifier call sites now explicitly verify historical sources and apply the new outer inverse before the existing directory-sync inverse. The new full account-query source and complete old test prefix are separately fixed. Current source tests from the integration owner pass; this does not replace actual fresh native emission. Recovered bytes are historical comparison inputs only. Current binaries retain the epoch fix and all four added Rust tests.

The initialization original roster remains four active tests plus one ignored child under `store::init_marker_tests::`; the new tests live in `store::native_account_query_tests::` and do not match that prefix. The original ingress source comes from a fixed Git revision. A separate current acceptance workflow's account-query count must explicitly advance from eleven to fifteen after actual native execution; this is not a reason to alter the historical initialization roster.

The installed `node_init_io_selfhost.manifest.json` also binds the old separate account-query test file. This source adapter does not refresh that publication or hide new tests. Current caller-source publication, current qualifier integration, and retention of the historical manifest/object identities remain the publication owner's task. These four pure-source tests do not establish HIA native execution, whole-node qualification, performance, or production activation.

## Independent current-wrapper review and standalone correction

`current_wrapper_independent_review.json` records an AST comparison: the six original Node qualification/execution helpers are unchanged, and the nine selected frozen historical files remain byte-exact. The fresh source roster includes the three new source controls and the complete current fifteen-test account-query module.

Review found another real current entry mismatch: standalone `qualify.py` still directly selected the frozen original source tests on the changed current store. Its actual direct source-only run produced one pass and one error; the logs and source interval are retained as `directory_original_current.*`. This failure was not hidden or relabeled as a successful run.

The integration owner then added `original_source_root`: an explicitly private, eleven-file materialization of the exact historical 808 input. It preserves every frozen test/helper identity and does not replace any validator. The unchanged original test file runs as a separate Python process in that historical root. The fourteen current source controls run against the real current root; Rust compilation continues to use the real current root. The existing `identity`, `save`, `run`, `symbol`, and `verify_elf` ASTs are unchanged.

The independent reviewer actually invoked this real helper and ran the frozen original tests: **2/2 PASS**, materialized files and current qualifier bytes unchanged. Evidence is in `standalone_source_review/review.json`, `historical-original-source.json`, and the `original-tests` raw logs. This closes the source-entry mismatch only. No compiler, Cargo, standalone native, six-ELF Node qualification, or activation was executed by this review.
