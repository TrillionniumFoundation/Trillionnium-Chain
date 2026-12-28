# V60 ordinary durable-mempool Cargo metadata successor

V60 qualifies the Cargo graph transition from the genuine
`d2fdf1054ac7ad6682b5bdc7c538be4971284d7a` source tree
(`1cdf43b4253a59579a02a15d5df945ae52aa681d`) to the ordinary Node
durable-mempool candidate. It preserves V58 and its earlier authorities. It does
not reuse V58 as current-source qualification, and it does not use the reserved
V59 authority.

## Reviewed transition

Both `trnm-mempool` and `trnm-pon-node` add the opt-in
`hia-mempool-durable-native` feature. M05 forwards it to the already declared
optional `sha2` build dependency; Node forwards it to M05. Both empty default
feature sets, every dependency declaration, both lockfiles, workspace membership,
registry packages and Cargo target rosters remain identical.

The complete normalized old graphs must equal the retained V58 current graphs.
Each current graph may differ only by the two feature declarations; only the
workspace `--all-features` graph may additionally activate those two features.
The fuzz workspace's `--all-features` selects fuzz-root features and does not
activate the new dependency feature.

Exactly three existing Cargo target source files change: M05 `build.rs`, M05
`src/lib.rs`, and Node `tests/local_mempool.rs`. Their complete before/after bytes
are bound by the authority. V60 additionally binds the imported Node store
implementation, its new test module, the new M05 build helper, three M05 native
publication files, the four unchanged batch/GC HIA and Rust bridge sources, and
three README files whose discovery fields already existed in the V58 graphs,
and the real Host test runner with its four unchanged observation/configuration inputs.
This supplemental roster is not a transitive native-compilation qualification.

## Reproducible checks

The [runner](../../../scripts/ci/hia_exact_ci_graph_v60.py) executes eight actual
`cargo metadata --locked --offline --format-version 1` commands: old/current,
workspace/fuzz, default/all features. It records each command, working directory,
stdout, stderr, exit code and duration. It binds actual Rust/Cargo 1.95.0 binaries,
all 165 registry archives, 34 Cargo documents, 482 distinct target sources, the 24
inherited README source bindings, and 18 supplemental inputs before and after
execution. The supplemental roster includes the three earlier README discovery
inputs, so all 26 crate README files and the fuzz README are present and bound. The
historical inputs are checked against the d2 Git tree, including filesystem modes.
Committed verification also checks the exact current Git tree and clean tracked
state. Raw observations live outside both source trees.

The [refusal suite](../../../scripts/ci/test_hia_exact_ci_graph_v60.py) executes a
fresh eight-command positive fixture before testing altered features, defaults,
dependencies, activation edges, target rows, duplicate identities, source bytes,
file modes, lock/archive bytes, historical authorities, compiler overrides and
workflow routing. Mocks only inject corrupted inputs in refusal controls.

`--mode generate` observes candidate bytes and emits the authority and normalized
archive; it never claims committed-current qualification. The suite's explicit
local `--candidate` option verifies frozen uncommitted bytes before publication
and labels the result accordingly. It cannot replace the exact committed-head
gate. Hosted CI never uses this option.

For committed local qualification, use the actual pinned toolchain binaries
instead of rustup proxy executables, a genuine independent d2 checkout, an
already populated locked Cargo cache, and fresh external output paths:

```bash
bash scripts/project-preflight.sh
unset RUSTC RUSTC_WRAPPER RUSTC_WORKSPACE_WRAPPER
export RUSTUP_TOOLCHAIN=1.95.0 PYTHONDONTWRITEBYTECODE=1
hia_metadata_bin="$(dirname "$(rustup which --toolchain 1.95.0 cargo)")"
export PATH="$hia_metadata_bin:$PATH"
python3 -B scripts/ci/test_hia_exact_ci_graph_v60.py \
  --historical-root "$HIA_D2_ROOT" --cargo-home "$CARGO_HOME" \
  --head "$(git rev-parse HEAD)" --metadata-output "$HIA_V60_OUTPUT/controls"
python3 -B scripts/ci/hia_exact_ci_graph_v60.py --mode local \
  --historical-root "$HIA_D2_ROOT" --cargo-home "$CARGO_HOME" \
  --head "$(git rev-parse HEAD)" --output "$HIA_V60_OUTPUT/observation.json"
```

`HIA_D2_ROOT`, `CARGO_HOME` and `HIA_V60_OUTPUT` are explicit operator-selected
directories. The runner refuses linked or noncanonical output paths and outputs
inside either source tree. The same exact-head commands run in hosted CI, where
the final runner additionally binds the pull request's head, base and merge tuple.

The current [dispatcher](../../../.github/workflows/hia-current-cargo-graph-v56.yml)
routes to the [V60 workflow](../../../.github/workflows/hia-current-cargo-graph-v60.yml).
The exact original dispatcher bytes remain in
[historical-v58-dispatcher.yml](historical-v58-dispatcher.yml). The workflow keeps
the draft PR 949, same-repository, exact-head and branch guards, and runs actual
Linux X64 and ARM64 metadata jobs with the complete pinned source inputs.

## Qualification boundary

Successful metadata, authority generation or refusal controls do not qualify
native machine-code behavior, SQLite ownership/atomicity, fuzz execution,
production activation or a complete native chain. The ordinary Node native
publication and retained runtime suites supply their own evidence. Local X64
metadata does not establish physical ARM64 execution.

## Observed candidate evidence

Generation used the final M05 publication, the fixed Host runner and the genuine
independent d2 checkout. Both runs below executed all eight real metadata
commands, with unchanged source, runner, tool and registry-archive identities
across the observed interval. The refusal suite passed all 15 methods and 261
recorded method/subtest outcomes, with no failures, errors or skips.

| Run | Durable job | Capture SHA-256 |
| --- | --- | --- |
| Authority generation | `1a2bc1c4ddc-49c7-6b8a` | `7cd08cb7862cefe1d7f3e8cb38457750247b088a127be12f6a456faca42c879c` |
| Uncommitted candidate controls | `1a2bc1dfe03-49c7-6bf0` | `b0c13c051c6876e1327f290dba2679e43a4ac7d5ad70a33ed54efd148abd8b5b` |

The generated [authority](../../../config/pon/hia-current-cargo-graph-v60.json)
has SHA-256 `c9ad6eb5a105feded09525c98eed45f557ccc98a3fd9581e0977b63c8d179205`.
The [normalized graph archive](normalized-graphs.json.gz) has SHA-256
`4337fda36ee76d11473dd44b6183d168e48922ea3981e4ff7d7744885bc8cbbb`.
The external `v60-candidate-evidence-r1.tar.gz` preserves 61 files, including all
raw command streams, exit codes, captures and the generated authority/graphs;
its SHA-256 is `e6722103d15c8722855070c9f2be9a29581a06a2868469400c1dc830e9cdd741`.

These observations explicitly report `exact_committed_current_qualified=false`.
The exact committed-head gates run separately after the integration commit;
neither candidate generation nor its refusal controls substitute for those gates.
