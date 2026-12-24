# Node initialization I/O publication

This helper publishes the reviewed, optional ordinary Node initialization I/O
composition. It does not run Cargo, a Node, a native I/O test, or a service.

## Complete registration

The starting registry is the thirteenth complete graph: 760 include entries,
with SHA256 ef22cc2f093b2d94ed29c3105d60d47236cf16c211b5a8db324dfbec8006fc84.
This increment adds the explicit empty include closure for
platform/node_init_io_v1/step.hepta. Removing the one exact added text fragment restores every byte of the prior
complete registry, including its existing insertion order.
The 67-byte isolated native compilation registry is rejected.

The additive migration registry retains all 66 prior additional foundations and
28 prior caller extensions. It appends platform/node-init-io-v1, whose only newly
owned HIA source is the step. The unchanged marker encoder retains its original
platform/sqlite-node-init-marker-encode owner. Its new build/qualification callers
are registered through one additive caller extension; the encoder is never
declared as a second owned source.

The existing M15 owners for trnm-pon-node and trnm-sqlite-io-boundary already cover
the ordinary caller and safe/unsafe boundary. The source-ownership inventory is
kept byte-for-byte unchanged. The frozen v1 migration graph, all nine global gates,
package ownership, retirement and activation flags remain unchanged.

## Source closure

install_publication.py requires the native step, minimal syscall transport,
header, contract, unchanged encoder, frozen static builder, pinned toolchain lock,
complete registry, both migration manifests and source-ownership inventory.
It also binds:

- Workspace Cargo.toml and Cargo.lock.
- Node Cargo.toml, every Rust source below its src directory, the existing
  native_node target and its current_elf_host support.
- SQLite boundary Cargo.toml, every Rust source below src, its original build.rs
  with the reviewed hook, and build_node_init_io.rs.
- The native step vectors/tests, typed File ABI harness, publication helper/tests,
  and all seven limited qualification runner/test files.
- The original project preflight script, its checker, the migration checker and
  the actual HIA toolchain driver.

Additional caller paths may be supplied explicitly. Generated native publication
files are forbidden in this roster, avoiding a self-referential source hash.
New Rust files appearing in either production source directory during a build
change the closure and are refused. The helper does not select other Node test
targets or examples. Complete application/dependency qualification remains a
separate task.

The source reader rejects symlinks, hard-link aliases, nonregular files and
observed replacements during a read. This is a controlled local publication
workflow, not an adversarial directory-race or atomic multi-file transaction
claim. The Cargo build module retains its existing lexical-root alias scope.

## Build and prepare

From the final Node14 checkout, with the documented pinned compiler environment:

    python3 hia/platform/node_init_io_v1/install_publication.py \
      --root /absolute/final/check-out \
      --output-dir /absolute/new/external/publication \
      --compiler "$HIA_NATIVE_COMPILER" \
      --compiler-sha256 "$HIA_NATIVE_COMPILER_SHA256"

The output directory must be new and outside the checkout. The helper invokes
the unchanged static_build.py with the same source, tooling and caller root and
every required caller. That builder runs the original --dev preflight, emits the
two actual Selfhost objects, renames their symbols, assembles the transport and
creates a deterministic three-member archive.

The helper verifies every manifest source group against the independently
captured source closure, both original/renamed object records, compiler and
toolchain identity, the full registry identity in each actual Selfhost receipt,
member order, exact public/private symbols and the one transport relocation.
It also reads every emitted object and the entire archive. Emission is recorded
as EMITTED_NOT_EXECUTED; it is never changed to an execution PASS.

The accepted archive is exactly 21,590 bytes with SHA256
071c52bf31dd65dbbb4bdc579f077e449e3d93718fd435fa4a35a98c536920c6.
The member order is node_init_io_step.o, node_init_marker_encode.o,
node_init_io_transport.o. There is one transport R_X86_64_PLT32 relocation at
offset 122, addend -4, to trnm_node_init_io_step_hia_v1. The step and encoder have
no external relocations.

The complete reviewable publication is written below the external output's
prepared/trillionnium/crates/trnm-sqlite-io-boundary/native directory:

| File | Binding |
| --- | --- |
| node_init_io_selfhost.hex | Canonical lowercase archive hex followed by one LF |
| node_init_io_selfhost.manifest.json | Exact fresh static-build manifest bytes |
| node_init_io_binding.rs | Exact manifest/hex/archive identities and strictly sorted SOURCES |

The Rust binding exports SOURCES, MANIFEST_BYTES, MANIFEST_SHA256, ARCHIVE_BYTES,
ARCHIVE_SHA256, ARCHIVE_HEX_BYTES, ARCHIVE_HEX_SHA256, COMPILER_SHA256 and
TOOLCHAIN_COMMIT with the types required by build_node_init_io.rs. The source
roster is the complete union of the four actual static manifest groups; duplicate
paths must have the same identity.

## Install

Add --install to the command to install that verified three-file set in the
checkout. A first publication requires all three destination files to be absent.
An identical publication is a checked no-op. Updating a previous complete
publication requires --expected-existing /absolute/prior/result.json and an
exact match of all three previous file identities.

All files are prepared before replacement. Files are synchronized individually,
published in hex/manifest/binding order, then the directory is synchronized.
The binding is published last. The group is not an atomic filesystem operation;
an interruption or disagreement is not reported as success, and the Cargo
source/manifest/archive checks refuse a mixed group. A partial pre-existing group
requires explicit investigation rather than inferred recovery or overwriting.

The helper recaptures the complete sources before and after installation.
Its result status is PREPARED_NOT_EXECUTED or INSTALLED_NOT_EXECUTED. It never
claims that a Node test, I/O test, service budget, cross-target gate or global
migration gate has passed.

## Functional and pure evidence

test_node_init_io_publication.py exercises only registration inverses, metadata
cross-bindings, archive parsing, Rust binding generation, source aliases,
publication replacement rules and command construction. Synthetic metadata
fixtures are explicitly labeled and do not establish native execution.

The existing native step, actual File ABI and limited ordinary Node qualification
have separate evidence. This helper neither reruns nor substitutes for those
scopes. The final checkout must still run the separately reviewed limited
qualifier before a Node integration result is claimed.
