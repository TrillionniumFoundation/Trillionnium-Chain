# Circuit Cell cap repair: independent review and source correspondence

## Independent producer/consumer review

The Chain repair is based on `d078e4effd39192d3193688c43840a9d37f4509d`.
The reviewed Hepta producer repair is based on
`48ad021075fbd44663a8166468a151fc28359ed3` from
`integrate/native-circuit-candidate-20261130-f84b`.

Reviewed the production diff, `test_circuit_cell_limits.py`, the producer's
registry/graph/measurement call chain, and retained before/after observations.
No blocking contract disagreement was found in the two cap repairs.

| Contract | Hepta producer | Chain archived consumer |
| --- | --- | --- |
| Model native chat protocol | Existing `_registry` check | New retained model-runtime check |
| Model caps: exact integer, positive, within Circuit budget | Existing `_registry` check | New per-model checks |
| Actual token counts: exact integer and within Circuit budget | Existing `measured_output` check | Existing count/array checks |
| Actual input within each model's cap | Newly enforced | Newly enforced |
| Actual output within each model's cap | Newly enforced | Existing declared-cap relation plus new common per-model check |
| Declared `max_new_tokens` exact integer and equals model cap | Newly rejects Python bool/float equality | Existing exact-integer rule preserved |
| Empty output and EOS semantics | Existing semantics retained | Existing semantics retained |

Producer `check_prediction` first invokes `_components`, which invokes
`_registry`, and then invokes `measured_output` before the added comparisons.
The comparisons therefore operate on already type-checked counters and model
limits. The new producer test file covers both slots, exact boundaries, eight
previously accepted negative cases, and existing empty/EOS termination behavior.
Its retained after log reports 20 tests, no skips, all passing. This independent
review did not rerun tests after the producer's required `just fmt` step.

`execution_binding` hashes `circuit_bundle.py` and its implementation dependencies.
The repair changes that execution identity. A new execution needs a newly frozen
bundle. The old bundle and evidence remain historical; rebinding historical
records would not establish that the new producer executed them. These tests do
not prove model execution, independent consumer use, source authenticity of every
retained field, model improvement, native payment, or production qualification.

## Three authorized Chain files updated

- `docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md`: appended the
  observed cap gap, original failures, scoped 38-test result, counterpart review,
  source-identity upgrade boundary and remaining qualification limits.
- `config/pon/pq-corpus-current-source-v2.json`: changed only that plan's current
  Git blob/SHA-256 and the aggregate current blob-map SHA-256.
- `scripts/ci/pq_corpus_current_v2.py`: changed its two corresponding expected
  hashes. Frozen inputs, replacement/addition rosters, HOLD/false fields and
  reader behavior are unchanged.

No index, commit, remote, workflow, historical evidence or other root-owned file
was changed by this follow-up. The original eight-line production repair and its
tests were applied separately by the parent agent.

## Exact identities after this follow-up

| Item | Digest |
| --- | --- |
| Plan Git blob | `f2ea32db730b3640a7e2f631fc067b66c10b6670` |
| Plan SHA-256 | `86c9139d93c3e460e397992bf9f5e32423162ff067d371a6d60cf9aed99fb3aa` |
| Current source-map SHA-256 | `86e0d88ca223ffed4cc056be136983a559cfb95ea0efac9e5d4394be37451f6a` |
| Current aggregate blob-map SHA-256 | `e09e17f151c33b02b6dd2985be5e889f0881c9c9d8132b1c2047466cbfaf1a9c` |

The preserved plan `frozen_git_blob` is
`a80c2c3157f6c55e7e9583d4f71ae7b5abe72432`. The aggregate contains 2,650 declared
paths: 2,613 frozen paths plus 37 existing additions.

## Executed observations

`bash scripts/project-preflight.sh` returned PASS in the real Git checkout,
development mode, 26 packages, branch
`fix/chain-circuit-runtime-caps-20261205-67ad8f`.

`PYTHONPATH=scripts/ci python -m unittest test_pq_corpus_current_v2 -v` passed all
18 unchanged controls in 0.071 seconds. The synthetic controls exercise actual
reader/coverage/provider checks with explicit fixture identity constants; they
are distinct from inspection of every declared real source path.

`python scripts/ci/pq_corpus_current_v2.py` returned exit 2 and REFUSE because the
sparse checkout lacked `.github/workflows/chain-hepta-closure-candidate.yml`.
The original refusal is retained in `source-map-inspection.log`. A subsequent
read-only scan found 1,498 missing declared paths and zero mismatched blobs among
the 1,152 materialized paths. Complete missing paths are in
`source-map-missing.txt`; `source-map-materialization.json` retains the scan.
This follow-up does not report a successful 2,650-path inspection. Restoring the
unchanged declared source and running the original checker remains required.

`git diff --check --` for the three edited files passed. Their reviewed diff is
`source-map-followup.patch`; unit output is `source-map-controls.log`.

## Completed continuation: restore original sources and close the input minimum

The preceding sparse-checkout REFUSE is an original intermediate observation,
not the final state. The fixed baseline branch's full name is
`fix/chain-learning-boundary-audit-20261204-5362`; its commit remains
`d078e4effd39192d3193688c43840a9d37f4509d` and its Git tree is
`7314e8294266d6b66196bcfd0dd610d45515d606`.

Five untruncated GitHub subtree responses cover all 1,498 absent paths. Their
subtree identities equal the fixed local commit tree, and all selected blob
identities equal the unchanged current-source map. The fixed Git tree also
records all 1,498 paths as regular mode-100644 blobs. The total restored file
content is 188,251,456 bytes: 1,733,842 bytes came from 246 existing local Git
objects; 186,517,614 bytes came from 1,252 fixed-commit raw HTTPS responses.
These are verified file-body byte counts, not a claim about HTTP/TLS overhead.

Restoration used at most six threads, took 733.300928 seconds, and completed
1,498/1,498 files with zero failures. Every downloaded body was checked for exact
byte length and Git blob identity before exclusive creation of an absent file.
No index operation or roster change was performed. The two repair sources,
plan, source map and checker all had identical SHA-256 values before and after
restoration. `source-map-materialization-result.json` records those comparisons;
`source-map-materialization-receipts.jsonl` retains each individual observation.
`materialize_source_map.py` and `source-map-download-plan.json` retain the method
and fixed input inventory. The original missing-source failure remains intact.

The original checker then exited 0 in 0.733501 seconds and verified all 2,650
declared paths. `source-map-inspection-restored.json` retains the full result.
This first successful inspection used the intermediate identities listed above.

### Additional lower-bound gap and final regression

The upper-limit review was followed by a direct comparison of minimum counts.
The Hepta producer already requires `input_tokens >= 1`; the Chain reader still
accepted zero after both slot counterexamples rebuilt token-array hashes, row
cost and outer summaries. `zero-input-before.log` preserves both expected
refusals failing on the first cap repair, while the empty-output positive control
passes. The input-only minimum is now one; the output minimum stays zero. No
new EOS/PAD or generation-strategy assumption was added.

The final two-file repair has eight frozen-contract test methods, including
both new boundary methods. The complete focused selection now has 40 methods.
It passed in the isolated pinned-source copy in 0.133 seconds and, after exact
integration into the real checkout, passed all 40 in 0.227 seconds. Both runs
explicitly use synthetic worker/policy/cost boundaries for publication controls;
neither executes a model, training, GPU work or native settlement.

The real-checkout preflight passed again with 26 packages before integration.
The old 38-method observations and `RESULT.json` retain their earlier source
identities. New evidence is in `ZERO_INPUT_RESULT.json`, `zero-input-before.log`,
`zero-input-final-focused.log`, and `final-shared-focused.log`.

### Final current-source identities and actual complete inspection

The sole development plan now includes the lower-bound repair, final 40-method
scope, actual complete-source result, retained original REFUSE, and the producer
counterpart [Hepta #8045](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8045)
at fixed commit `b3b74814f230134bcce7b977cac0790c38be8e37`.
Only the already-declared plan's current identity and the two corresponding
checker constants were rebound. Frozen inputs, path rosters, original frozen
plan blob and all HOLD/false qualification fields remain unchanged.

| Final item | Identity |
| --- | --- |
| Production reader SHA-256 | `bddc52703b1cd2b8e1a99b46900c69a6882f920e6974499b651146778527482d` |
| Test source SHA-256 | `99c3c520e1f5743aa00e74f894cd49fe5fe9c472b4974809c1fe820019894bb9` |
| Plan Git blob | `9e7d92ea386019e27ceff915a8067809ab6a7450` |
| Plan SHA-256 | `5d2524cab31ca1538b1c97856050842ce846802f36680d28436191c030974ede` |
| Current source-map SHA-256 | `292e8380e5267044b2d80ec1e1af29ea9590e228919b0576b79c1eeb2dcabdbe` |
| Current aggregate blob-map SHA-256 | `3cb8b4cdb038f0bec41300a82c58aa067111cd2c992c820c4d8714f40b0df853` |
| Current checker SHA-256 | `b99736c3214ab0c8066cab8c5a03db933765c3c28a8efe569f10512e75526271` |

On this final five-file composition, `python scripts/ci/pq_corpus_current_v2.py`
exited 0 in 0.885783 seconds, reported
`current_source_correspondence_checked=true`, and checked all 2,650 declared
paths. The final source map and all five files have identical hashes before and
after that inspection. Its exact output is retained in
`source-map-inspection-final.log` and `source-map-inspection-final.json`.
The result remains `status=HOLD`, `source_revision_bound=false`, and
`production_activation=false`; every other qualification remains false/null.
No successful native cryptography, consensus, deployment or model campaign is
inferred from this passing declared-source correspondence.

The final five-file diff passes `git diff --check` and is retained as
`final-five-files.patch` (SHA-256
`de2e99bc69841bb9b28938806e53da87db7821b22fb9c57e608bac54d33a7237`).
`source-map-followup-final.patch` retains the final three-file plan/map/checker
diff. No index, commit or remote mutation was performed by this follow-up.
