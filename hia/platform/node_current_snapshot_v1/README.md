# Current Node snapshot qualification

This controller is an explicit successor to the fixed 4fa93f30 source admission.
It executes the retained Node initialization, filesystem and TCP product gates
against one actual current checkout. Historical controllers, pins and assertions
remain unchanged.

The six current Node archives retain all 49 members: initialization 29,
directory sync 2, database metadata 2, owner metadata 2, path primitives 12,
and existing owner 2. The additional TCP archive retains both objects. Current
source publication uses hia.platform.node_integrated_source_v3.publish and its
complete current Worker publication prerequisites. This controller, this
document and its refusal tests must appear in the producer's input source
roster before native emission.

## Source admission

The prepare command requires an installed current v3 publication and the real
fresh TCP result.json with its static-artifacts.v1 schema. Checked-in metadata
alone is insufficient. Admission revalidates all six producer manifests, actual
archives, complete native member rosters, source maps, command receipts,
generated bindings and exact installed output bytes. The original TCP final
selection verifier validates compiler, assembler and symbol-rename commands,
original objects, archive and source records.

Only three explicit source literals change inside privately loaded final
selection functions: the admission schema, its fixed-parent diagnostic, and the
result label. Complete function text is reversibly checked. The real current
parent replaces the fixed parent in the private function globals. All original
native, Cargo, ELF, relocation, source and interval refusal operations remain.

Admission records the real current Git HEAD and tree, index and tracked-status
identities, complete current source bytes and physical modes, reviewed current
callers, generated native outputs and executable tool identities. Generated
Node or TCP outputs cannot enter their own producer input maps. Missing files,
symlinks, hardlinked evidence, duplicate JSON keys, altered references and stale
publications are refused. Git input reads disable implicit lazy fetching.
Missing exact historical objects must be hydrated before admission.

The original Cargo metadata check is retained with one explicit complete
current roster of four local build owners: data availability, mempool, SQLite
I/O boundary, and transport. Each complete build script is byte pinned.
Unrelated native features remain forbidden. Historical allowed-helper sets and
functions are not edited.

## Historical source-only regressions

The 52 retained binding regressions intentionally validate earlier complete
source identities. They execute against the real committed bytes of
9e081861ec1b6eccb6c6ff6fb828c2f2fb64dfa4, tree
b36de36ba8fb5cbf365f6596a0cc6e52294ab3c7. The complete retained product
controller and shared checks have the same bytes in that publication and in
the successor's reviewed core.

Admission creates a separate source-only view with no .git directory. Every
historical file is verified against its committed Git blob. Complete reversible
transitions cover every byte and physical mode, including files absent on
either side. Both directions, exact view rosters and current inputs are
verified before and after the regressions. Extra files, directory aliases,
changed modes, changed bytes and altered proof roles are rejected.

The historical view is never a current HEAD, Cargo source, current product
result or substitute for current execution. Historical regression success is
recorded separately from current native product success.

## Complete product execution

The run command revalidates the admission before product execution. It retains
the original 44 commands in their original order:

| Retained operation | Commands |
| --- | ---: |
| Before/after Git HEAD, index and tracked status | 6 |
| Original project preflight and Rust version | 2 |
| All 52 source regressions in the proved historical view | 1 |
| Default/selected metadata, three Cargo builds, rosters, original tests and strict Clippy | 26 |
| Original scoped Rust formatting | 1 |
| Real CLI status/recover across both backends and both profile directions | 8 |
| Original product roster | 44 |
| Original TCP rosters and eight behavior tests in each profile | 20 |
| Complete command count | 64 |

All six actual and copied Cargo executables undergo complete loaded-native-text
inspection and original link-provenance checks. Every original ELF mutation
control is executed. The original CLI gate compares complete stdout and
persistent store bytes across both cold-reopen directions. Final verification
rereads original command receipts, executables, build-script output, selected
archives, source inputs, physical modes, tools and CLI store snapshots.

The original 44-command environment retains CARGO_PROFILE_DEV_DEBUG=0,
separate fresh Cargo target directories per build role, locked offline Cargo,
strict selected features and pinned Rust 1.95.0. This is distinct from the
ordinary durable Node --extended gate, which retains its own original Cargo
profile. Results from these two gates are not interchangeable.

## Invocation

Use canonical absolute paths. Every output directory must be fresh and outside
the checkout. The settings JSON has exactly five existing path fields:

    {
      "home": "/absolute/home",
      "rust_bin": "/absolute/rust-1.95.0/bin",
      "cargo_home": "/absolute/cargo-home",
      "hia_toolchain_root": "/absolute/exact-f33d8da-toolchain",
      "hia_compiler": "/absolute/pinned-native-compiler"
    }

Prepare source admission:

    python3 -B -m hia.platform.node_current_snapshot_v1.qualification_controller prepare \
      --output /absolute/fresh-admission \
      --publication-result /absolute/fresh-node-publication/result.json \
      --publication-sha256 ACTUAL_PUBLICATION_SHA256 \
      --tcp-result /absolute/fresh-tcp/result.json \
      --tcp-result-sha256 ACTUAL_TCP_RESULT_SHA256 \
      --settings /absolute/settings.json \
      --settings-sha256 ACTUAL_SETTINGS_SHA256

Run the complete product and refusal gates:

    python3 -B -m hia.platform.node_current_snapshot_v1.qualification_controller run \
      --output /absolute/fresh-product-qualification \
      --admission /absolute/fresh-admission/admission.json \
      --admission-sha256 ACTUAL_ADMISSION_SHA256

SOURCE_ADMITTED_NOT_QUALIFIED means input admission only. Product PASS is
written only after every original command and source/native/error check
finishes. Neither stage claims whole Node, whole Chain, ordinary ARM execution
or production activation. Scope remains the reported original Node
initialization, filesystem and additional TCP obligations.

Focused pure refusal tests:

    python3 -B -m unittest -v hia.tests.test_node_current_snapshot_qualification
