# Scoped Node initialization and cleanup qualification

This is a separately versioned continuation of the frozen Node14 qualifier.
It uses the same ordinary Node entry, original initialization tests, cold reopen
paths and development CLI operations. It adds complete verification of the
cleanup step and transport in the selected archive. It does not qualify an
entire Node test roster, research execution, a production service, or cryptographic
hardness.

## Product route and exact source recovery

Selection still requires both the Node feature hia-node-init-io-native and
TRNM_NODE_INIT_IO_PROFILE=selfhost. The existing boundary build emits
node_init_io_hia only for the paired selection. Cargo.toml and both existing build
files retain their Node14 bytes. The boundary lib adds only the selected
node_init_cleanup module export; the existing wrong-profile compile error stays.

The cached intent, SQLite commit and init-committed cut keep their original
order. At the original post-commit cleanup location, default execution retains
the exact remove_file(marker) followed by sync_dir(&directory). Selected execution
calls the safe path-framing boundary and the real HIA cleanup owner. The HIA
owner controls the original path-validation phases, unlink, open, fsync and close
semantics described in CONTRACT.md. No Rust filesystem fallback is introduced.

The current store is 397038 bytes /
e329bb588b7b95c162fa58b501d2321ec96afa56647fcc6997ed6b61ca9d86a0.
The outer inverse restores the exact Node14 store, 396773 bytes /
1b267993f47cb86496d3d222d0f486c67208f760784a347913821ba1b8b7cd9d.
The frozen Node14 inverse then restores the original 394623-byte store /
9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820.
The original 103-byte cleanup statements and all 17519 bytes of init_marker_tests
remain exact. Current-file entry points reject a parent or earlier independent
feature candidate as current.

The selected boundary lib is 2939 bytes /
4cb5fd527fe309202a3800fbd69b4b009ecc1ad888a92920b069d7f5fa269da6;
its inverse removes the exact 94-byte module declaration and restores the
2845-byte Node14 parent /
411ee8ce672f2fb6b8139be89339a6d76d0c06c7bb654a42a2391157fbe326df.
The 7775-byte path boundary retains the body already exercised by the independent
standalone cleanup I/O evidence. No Node or Cargo execution is claimed by preparing
this qualifier.

## Complete selected archive

The selected archive keeps all three Node14 object bytes and appends exactly
node_init_cleanup_step.o and node_init_cleanup_transport.o. The five-member
archive is 47426 bytes /
ef3f0b0168dd3ec047c1a57d0f7acb2eb01bd9e454c6a173f230f0591cecd0f4.

The v2 manifest uses schema
trnm.node-init-io.complete-cleanup-static-publication.v2.
Its prior_three_manifest is the actual predecessor emission manifest for the
same source interval, with the old archive identity and old member metadata.
The old compiler, six native source identities, support/tooling/caller maps and
two emission records must agree with the complete publication. The two private
step symbols and two relocation records are explicit and mandatory. The old
transport calls its step at offset 122; the cleanup transport calls its step
at offset 81. Both use R_X86_64_PLT32 with addend -4.

The inspector validates all five complete .text regions in each selected actual
Cargo ELF, resolves each CALL against its corresponding private step, checks the
old shared transport entry offsets, and compares the actual R-X PT_LOAD bytes.
Default ELFs must contain none of the five public native symbols, either private
step or the old transport anchor. The actual Cargo-linked archive is read back
and compared with the complete source-bound publication.

Sixteen negative controls mutate only in-memory copies of a real selected ELF:
five full-text corruptions, two resolved-CALL corruptions, seven missing public
or step symbols, selected-as-default refusal, and one actual PT_LOAD offset
mutation. Each must produce its exact intended diagnostic. No mutant is saved
as executable or run. An unrelated exception or a zero-test result never counts
as success.

## Unchanged benign execution roster

Only these four active library tests execute directly, under both profiles:

- store::init_marker_tests::initialization_marker_read_is_bounded_and_propagates_io_errors
- store::init_marker_tests::initialization_marker_preserves_exact_context_errors
- store::init_marker_tests::initialization_marker_recovery_and_cold_reopen_preserve_state
- store::init_marker_tests::initialization_marker_rejects_special_files_and_post_precheck_substitution

The original ignored helper
store::init_marker_tests::initialization_marker_special_file_child is listed
separately and runs only through its unchanged original parent test. The sole
integration test is
test_initialization_process_cuts_recover_only_the_owned_context.
It must witness exit 86 at init-intent, init-schema, init-before-commit and
init-committed, in that order. The complete original test file and support helper
remain source bound. No other test/example is selected.

For each profile the exact Cargo action map is:

- metadata: locked, offline, format-version 1, x86_64-unknown-linux-gnu.
- ordinary-build: build -p trnm-pon-node --bin trnm-pon-node.
- unit-build: test -p trnm-pon-node --lib --no-run.
- integration-build: test -p trnm-pon-node --test native_node --no-run.
- clippy: clippy -p trnm-pon-node --lib --bin trnm-pon-node --test native_node -- -D warnings.

Every build action supplies the workspace manifest, --locked, --offline and
--message-format=json-render-diagnostics. The selected profile alone adds
--features hia-node-init-io-native and the paired environment variable.
Metadata uses the package-qualified feature name. No all-targets, all-features,
example or whole-workspace test command is added.

Actual Cargo JSON identifies each executable by package, target name, kind,
source path, feature set, test role and its dedicated target directory. Only
ordinary, library-test and native_node integration roles are accepted. Source
and dependency inspection retains the previously reviewed dormant-build fences;
an unreviewed active local build helper is refused.

Rustfmt checks the prior ten explicitly listed files plus the cleanup boundary
and its unchanged standalone harness, with skip_children=true. It does not
recursively select unrelated modules.

## Eight real CLI observations

For each of legacy-v2 and authenticated-v1, a fresh store is created by default
status and reopened by selected recover; another fresh store is created by
selected status and reopened by default recover. All eight calls retain the
original development arguments: genesis-time 1, workers 1 and logical-now
1800010000. The complete stdout bytes and every persistent file's bytes, mode and
link count must match across profiles and after each cold reopen. The initialized
store must retain native.sqlite and owner.lock and must not retain initializing.json.

This exercises the real ordinary initialization and cleanup route. The standalone
I/O tests are separate prior evidence; their results are not substituted for an
ordinary Node call. The status fields remain complete opaque functional outputs;
existing cryptographic construction and libraries are unchanged.

## Sources, commands and final interval

The source contract schema is trnm.node-init-cleanup.qualification-source.v1.
It captures the complete current Node package/dependency source census, original
and new platform files, both Cargo manifests, unchanged build modules, active
store and boundary, both inverse layers, all historical Node14 qualifier pins,
native sources/registry/tooling, and the generated publication triple. The
generated triple is bound separately from the manifest's own four source groups.
Overlapping source keys must agree, and no group may silently omit its callers.

The controller can prepare a plan without building or executing Node. A later
explicit run requires the exact source-contract SHA. The prepared plan records
the actual argv list, complete constrained environment, original roster and
eight CLI calls. Separate per-profile target and temporary directories are
mandatory. The established Rust1.95 and isolated desktop Cargo cache are retained;
ambient flags, unrelated native profiles and credentials are not copied.

Every real subprocess records its argv, working directory, allowed environment,
original stdout/stderr, exit code, launch error and timeout status. A timeout
that races to exit zero remains a failure. End-of-run checks reread every
command receipt and stream, Cargo executable and copied ELF, actual linked
archive and captured archive, CLI store and captured file, source, tool,
Git HEAD/index and source contract.

The qualification report schema is
trnm.node-init-cleanup.initialization-qualification.v2.
PASS requires five original tests per profile, eight CLI observations, six
actual Cargo artifact roles, all five archive members, sixteen exact ELF
controls, both strict Clippy runs and the scoped Rustfmt check. The report
retains whole_node_qualified=false and production_activation=false.

## Pure regression preparation

The pure test module uses an explicit five-member publication and already-linked
ELF as static fixtures. It never builds Cargo, executes Node, calls a native entry
or runs a mutant. A freshly linked calibration shared object may be used only
to test the inspector; this is clearly classified as link/static evidence,
not Node or I/O execution. The original Node14 qualifier and its nineteen test
bodies remain untouched in their original files.

The new tests cover scoped argv and rosters, profile isolation, artifact/source
roles, actual archive and manifest completeness, predecessor preservation, both
step/transport contracts, current store and library inverse rejection, historical
source pins, strict process refusal, timeout race handling and final stream
integrity. Actual full Node qualification remains a later Root-owned run.


## Separate Cargo output directories by build role

Each profile uses a separate target directory for each artifact-producing Cargo
action. `ordinary-build` writes to `targets/<mode>/ordinary`, `unit-build` to
`targets/<mode>/unit`, `integration-build` to `targets/<mode>/integration`, and
strict Clippy to `targets/<mode>/clippy`. The execution plan records all five
action environments in `cargo_env`; metadata and the runtime tests retain the
original profile environment.

This prevents the implicit ordinary executable produced for an integration test
through `CARGO_BIN_EXE` from replacing the ordinary executable already captured
from the development build. The q2 observation identified that replacement in
both profiles after all 43 commands returned zero. That q2 result remains a
failure. A later qualification must complete every existing final check against
its own unchanged original Cargo paths and copied ELF files.

The three copied paths per profile remain `<output>/<mode>/ordinary.elf`,
`unit.elf`, and `integration.elf`. Cargo arguments, the command count, the four
active original unit tests, the original ignored child reached through its
parent, the four-cut integration test, and the eight fixed initialization CLI
calls remain unchanged. Build-script outputs, linked archives, source intervals,
and both the original and copied executable identities are still checked at the
end of qualification.

The thin qualification entry adds three pure regressions: planner/runner
environment agreement, a synthetic shared-target overwrite witness paired with
the isolated positive case, and rejection of an otherwise valid artifact from
another role's target directory. Synthetic bytes in these tests are never
executed. These controls supplement the retained original test capsule; they do
not constitute a Cargo or Node qualification run.

Node15 retains its complete five-member archive inspection and all sixteen exact
ELF controls. A full Node15 qualification still requires its actual installed
source contract and selected Cargo ELF after the real Node14 parent handoff.
