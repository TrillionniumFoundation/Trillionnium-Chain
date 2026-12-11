# CPQ1 current-provider CI gate v2

## Purpose and result contract

This migration lets the three existing CPQ1/PQ/throughput workflows check the current `RustCrypto/ml-dsa-0.1.3` source through the existing V4 provider inspector. It preserves the original CPQ1 profile predicates and their historical `RustCrypto/ml-dsa-0.1.1` identity.

The entry point is `scripts/ci/cpq1_provider_current_gate_v2.py`. A successful source check returns `result: PASS`, `status: HOLD`, and false qualification flags. `historical_profile_accepted_for_new_provider` and `historical_profile_relabelled` remain false. An exception or failed predicate returns `REFUSE/HOLD` with a nonzero exit code. There is no provider-success fixture switch or fallback path.

The old `scripts/ci/cpq1_current_gate.py`, its original predicate implementation, and the historical V1/V2 corpus maps retain their existing meaning. Their historical profile is not a qualification for the new provider.

## Source and execution identities

The migration has two explicit source contracts:

| Contract | Fixed reference and checked scope |
|---|---|
| CI migration | `fb77b83597e913c476876cb221ca9dfa5dbe8646`; complete historical workflow bytes, preserved execution modules, and the explicitly declared new orchestration domain |
| Existing V4 provider correspondence | Baseline `948770dc3cc30e242afe8981d6940780ee961784`, tree `320ee2bc1aa9806e132313943be7848a879c8ce2`; its existing 2,676 preserved declared paths, mandatory supplemental input, provider bindings, and current coverage predicates |

`config/pon/cpq1-provider-current-gate-v2.json` declares nine orchestration inputs: the wrapper, migration comparator, new wrapper test, this manifest, `test_cpq1_current_gate.py`, `test_pq_provider_current_ci_v4.py`, and the three workflow files. The wrapper requires exact agreement with that roster and the manifest's false qualification flags.

The wrapper checks actual committed Git objects and corresponding working files. For a head invocation, actual HEAD must equal both the externally expected tested commit and candidate commit. For a prospective merge, actual HEAD must equal the expected tested commit, and its ordered parents must be exactly `[expected base, expected candidate]`. All supplied commit identities must be complete hexadecimal commit IDs. The workflow event supplies the expected identities; a local checkout's HEAD alone is not an independent CI expectation.

Five execution modules remain byte-identical to the migration baseline and match the manifest's complete SHA-256 values: `pq_source_reader.py`, `check_pq_research_integration.py`, `pq_corpus_current_v2.py`, `cpq1_current_gate.py`, and `check_pq_source_provider_candidate_v4.py`. Imported modules must resolve to the intended source files and match committed bytes.

The wrapper binds the orchestration files, V4 configuration, and original semantic inputs before invoking the unchanged `_check_original_contracts`. It then calls the real V4 `inspect`, requiring the actual returned source commit/tree and qualification fields to match. It rereads bound inputs and checks the Git snapshots before returning. The existing native recorders and workflow source checks retain their separate responsibilities for execution-time source evidence.

## Workflow migration and retained execution

`scripts/ci/cpq1_ci_migration_v2.py` performs a complete-byte comparison against the fixed historical workflows after an ordered set of declared, single-match substitutions. An absent/repeated substitution or any unrelated byte change is refused. The declared edits select the new source gate, add its contract tests and trigger inputs, and provide the exact checkout identity needed by that gate.

Every PR filter includes all nine bound orchestration paths exactly once, including the provider CI test and the other two workflow files. Cross-workflow triggers are required because the comparator reads all three workflows. The new test derives its expected paths from the wrapper's declared domain and refuses duplicate patterns. Existing push and dispatch policies are retained. This is coverage of the declared orchestration inputs, not a claim that every transitive repository file triggers all three workflows.

| Workflow | Retained matrix and job limits | Retained native execution |
|---|---|---|
| `cpq1-full-content.yml` | `ubuntu-24.04` and `ubuntu-24.04-arm`; 40 minutes per job | Locked workspace/fuzz graphs; retained package libraries, feature libraries and doctests; history tests; format and strict clippy; original command recording and failure artifacts |
| `pon-pq-system-continuation.yml` | Both runners × head/prospective merge; original three 25-minute jobs and 90-minute native-system job | CPQ1 observations, independent primitive and SDK checks, complete required native selectors, library regression, strict clippy, ignored cost observations, and original receipt handling |
| `pon-throughput-evidence.yml` | `ubuntu-24.04`; 20-minute evidence-controls and 45-minute native-components jobs | Original evidence controls/reproduction and release component build/execution, plus source-before/source-after evidence |

The original eight CPQ1 test IDs and ten provider CI test IDs are retained. Their workflow assertions inspect fixed historical source and then require the exact migration; they are not removed to accommodate changed workflow strings. The existing V4 CI driver keeps its 21-plus-10 named-control registry. The 13 migration contract tests are a separate suite and do not replace those controls or native execution.

## Qualification boundary

The wrapper always retains these false fields:

- `native_profile_contract_qualified`
- `native_cryptography_qualified`
- `whole_chain_pq_qualified`
- `production_activation`
- `old_campaign_qualification_transferred`

V4 dependency-graph and provider correspondence checks do not establish a complete dependency source audit or theorem applicability; the V4 qualification fields remain unchanged. A metadata/source PASS also does not prove the native workflow outcome, performance target, whole-chain post-quantum security, PoN correctness, or completion of a W1 proof. Each requires its own actual evidence. A test name, registered selector, local fixture pass, or generated map is not an execution receipt for that work.

## Verification commands

Run these from the real committed repository with the fixed baseline Git objects available. The expected commit values must come from the reviewed commit or CI event being tested. These are verification instructions, not a record that the commands have already succeeded.

```bash
bash scripts/project-preflight.sh --audit
python3 -B scripts/ci/test_cpq1_provider_current_gate_v2.py -v
python3 -B scripts/ci/test_cpq1_current_gate.py -v
python3 -B scripts/ci/check_pq_source_provider_candidate_v4.py --repo .
python3 scripts/refresh_distributed_source_inventory.py --check
```

For an actual candidate-head checkout:

```bash
: "${EXPECTED_HEAD:?Set the independently expected candidate commit}"
python3 -B scripts/ci/cpq1_provider_current_gate_v2.py \
  --root . --kind head \
  --candidate "$EXPECTED_HEAD" --expected-commit "$EXPECTED_HEAD"
```

For an actual prospective-merge checkout, supply the candidate, base, and tested merge identities separately:

```bash
: "${EXPECTED_HEAD:?Set the expected candidate commit}"
: "${EXPECTED_BASE:?Set the expected base commit}"
: "${EXPECTED_TESTED:?Set the expected prospective-merge commit}"
python3 -B scripts/ci/cpq1_provider_current_gate_v2.py \
  --root . --kind prospective-merge \
  --candidate "$EXPECTED_HEAD" --base "$EXPECTED_BASE" \
  --expected-commit "$EXPECTED_TESTED"
```

The existing V4 named-control driver remains the integration check for its complete test registry. On an actual candidate-head checkout, provide an absolute, new output-file path outside the repository; its parent directory must already exist:

```bash
: "${EXPECTED_HEAD:?Set the independently expected candidate commit}"
: "${PROVIDER_CONTROLS_RECEIPT:?Set a new absolute receipt-file path outside the repository}"
python3 -B scripts/ci/pq_provider_current_ci_v4.py controls \
  --repo . --expected-commit "$EXPECTED_HEAD" \
  --output "$PROVIDER_CONTROLS_RECEIPT"
```

When `GITHUB_ACTIONS=true`, that driver also requires the existing workflow's invocation-bound job clock. Running its controls command alone does not replace the full owner workflow, its original controls, stage outcomes, finalizer, or native jobs.

## Updating source maps

Changes to existing V4-mapped paths require reviewed correspondence and a complete candidate content-map digest recomputed from actual Git blobs. New orchestration paths use the explicit manifest above; they must not be silently appended to V4's preserved historical domain. The seven historical V4-preserved files and qualification metadata remain unchanged.

The distributed source inventory must be regenerated by `scripts/refresh_distributed_source_inventory.py` to include the new configuration, then checked in the final tree. A staged-tree calculation is preparation only. Final verification must use the actual committed candidate and, where applicable, the actual prospective merge. This specification publishes no candidate PASS digest or fabricated execution result.
