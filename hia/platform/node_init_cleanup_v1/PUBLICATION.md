# Complete Node initialization I/O and cleanup publication

## Scope

This publisher composes the existing Node initialization I/O archive with the
post-commit cleanup step and its minimal syscall transport. The original three
object members are byte-identical. The two appended members implement the
separately tested cleanup ABI. Static emission, source-bound installation,
standalone I/O tests and ordinary Node qualification are separate evidence
scopes. This command executes neither a Node nor native I/O.

Selection continues to require both the existing
`hia-node-init-io-native` feature and
`TRNM_NODE_INIT_IO_PROFILE=selfhost`. The existing `node_init_io_hia` build cfg,
Cargo forwarding and source-bound build module remain in use. There is no new
independent feature, no fallback and no new crate or lockfile dependency.

## Exact five-member composition

The deterministic archive is `libtrnm_node_init_io_hia.a`, 47,426 bytes with
SHA256 `ef3f0b0168dd3ec047c1a57d0f7acb2eb01bd9e454c6a173f230f0591cecd0f4`.
Its canonical lowercase hexadecimal encoding, including one final newline, is
94,853 bytes with SHA256
`2c25852b9f2c6115f80a984b3e646a0b77c9766e59584fa87fee78aedb6d6237`.

The member order is fixed:

1. `node_init_io_step.o`
2. `node_init_marker_encode.o`
3. `node_init_io_transport.o`
4. `node_init_cleanup_step.o`
5. `node_init_cleanup_transport.o`

The first three members reconstruct the unchanged predecessor archive:
21,590 bytes with SHA256
`071c52bf31dd65dbbb4bdc579f077e449e3d93718fd435fa4a35a98c536920c6`.
The builder verifies complete object bytes, complete text sections, relocation
sections, defined symbols, exact archive ordering and each extracted member.
It does not infer equality from a function prefix or a symbol's presence.

The cleanup step object is 24,464 bytes with SHA256
`ca3010a3056756c16c761631719aff82b157681f474ca28b71402f7b9053dd5e`;
its transport is 1,120 bytes with SHA256
`01eb3f7c9a32d199d18d867cf80bc0953eb532ef480bc9f88dcbf50f1f7a8988`.
The two transports have distinct, exact calls to their private HIA step:
the existing relocation at byte 122 and the cleanup relocation at byte 81,
both `R_X86_64_PLT32` with addend -4. No new external syscall policy is
introduced by the archive constructor.

## Preserved predecessor and complete source graph

The original `node_init_io_v1/static_build.py` and
`node_init_io_v1/install_publication.py` remain byte-identical and are checked
before import. The new builder invokes the former to emit the three-member
predecessor, then emits and appends the two cleanup members. The new manifest
has schema `trnm.node-init-io.complete-cleanup-static-publication.v2`.
It embeds the complete actual predecessor manifest in
`prior_three_manifest`, including that build's current source and registry
identities, rather than reusing an earlier manifest with stale source hashes.

The component registration adds one standalone include entry to the complete
761-entry predecessor graph, yielding 762 entries. The migration registration
adds one cleanup foundation, yielding 68 additive foundations, and records the
new callers of the existing initialization step and marker encoder. Undoing
these exact changes restores the complete fourteenth registration bytes; the
unchanged predecessor validator then verifies its own thirteenth predecessor.
The isolated test registry is never installed. Existing source owners,
retirement declarations and all nine open global gates remain unchanged.

The publisher binds the union of native source, support, tooling and caller
maps. This includes the complete current registry, migration/ownership files,
all ordinary Node and SQLite boundary Rust sources, exact build files, the
original limited Node test target and its support, and both generations of
publication and limited-qualification helpers. The final shared-feature store,
boundary module export and cleanup bridge have explicit reviewed identities.
Required files must actually exist; no pending qualifier or placeholder is
accepted. Generated publication files cannot recursively enter this source map.

## Publish three files

Run from the final assembled checkout, with the pinned compiler and toolchain
environment already established:

```bash
python3 hia/platform/node_init_cleanup_v1/install_publication.py \
  --root /absolute/final-checkout \
  --output-dir /absolute/new-external-evidence \
  --compiler /absolute/pinned/native-compiler.elf \
  --compiler-sha256 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54
```

The default prepares an independently inspectable publication in the external
output directory. Add `--install` to write the following exact group beneath
`trillionnium/crates/trnm-sqlite-io-boundary/native/`:

- `node_init_io_selfhost.hex`
- `node_init_io_selfhost.manifest.json`
- `node_init_io_binding.rs`

For replacement, also provide `--expected-existing /absolute/prior/result.json`
from a complete accepted predecessor v1 or current v2 installation. The existing
bytes of all three files must match that receipt. Missing, partial or changed
prior groups are rejected. An identical group is a no-op. Staged files are
synced and the binding is replaced last; this is a checked three-file update,
not a claim of crash-atomic multi-file replacement.

The binding exposes the constants expected by the unchanged build module:
`MANIFEST_BYTES`, `MANIFEST_SHA256`, `ARCHIVE_BYTES`,
`ARCHIVE_SHA256`, `ARCHIVE_HEX_BYTES`, `ARCHIVE_HEX_SHA256`,
`COMPILER_SHA256`, `TOOLCHAIN_COMMIT`, and strictly sorted `SOURCES`.
Source identities are checked before emission, after emission, before installation
and after installation. Successful emission is reported as
`EMITTED_NOT_EXECUTED`; installation is `INSTALLED_NOT_EXECUTED`.
Neither result substitutes for the limited ordinary Node qualifier.

## Registry effects on other installed profiles

Both existing Worker decisions and Worker clock publications bind the complete
component registry. Changing that registry requires refreshing their source
manifest and Rust binding against the final assembled checkout. Their encoded
archives must remain byte-identical to the actual accepted parent. The cleanup
publisher neither refreshes those profiles nor silently reuses stale bindings.

Project corpus pins must likewise be refreshed only for actual changed paths
already present in the final parent's corpus. Do not regenerate unrelated
historical pins or reuse an older worktree's blob identity.

## Validation boundaries

Pure controls exercise registration restoration, source closure, both generations
of emission receipts, all five member identities, both call edges, generated-file
cycle rejection and exact prior-publication replacement. Synthetic metadata in
these tests is explicitly not native execution.

The separately owned limited Node qualifier covers initialization and cold
recovery only. Whole Node tests, research examples, production services,
physical power-loss acceptance, general cross-target support, package retirement
and whole-chain completion are outside this publication claim. Previous failed
preparations and actual I/O evidence retain their original bytes and scope.
