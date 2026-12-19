# Model admission qualification, 2026-12-08

This evidence certifies the exact source commit
`b40451ef55b12a2f82a66433c9718bfac667c320`. The commit adding this
directory is an artifact-only successor; it does not relabel the tested source.

The actual Rust 1.95.0 complete original M06 lib-test and the native HIA owner
passed all 91 histories: 3,979 commands, 327 model queries, and 171 admission
operations. The original producer executed 21 cases, including 20 actual
admissions. All eight integrity tests passed, and the final complete source and
binary fences passed.

## Files and verification

- `model-admission-b40451ef.tar.xz`: canonical raw evidence archive,
  16,922,096 bytes; SHA256
  `a5850cb23dc9b0e815f297436e54fa6820e2eccdb5f1965fe3b5d67afd27685d`.
- `model-admission-b40451ef.members.json`: every archive member's size,
  SHA256, and normalized mode, checked by reading the completed archive;
  132,530 bytes; SHA256
  `5743683fde1961ecd45cdee82f04db2160af36680aa810731e94ebb362924aa4`.
- `model-admission-b40451ef.summary.json`: exact-source outcome, preserved
  scope limits, exclusions, and readback summary.

The archive contains 666 regular files totaling 210,406,130 uncompressed bytes.
It retains all original and native observations and raw process streams, the
actual tested Rust binary, native ELF, build receipts, source manifests,
append-only test overlays, and the integrity/qualification command logs.
`ARCHIVE_SCOPE.json` states the claims and reconstruction procedure.
`MEMBERS.json` lists the content members; the external member manifest also
covers that manifest itself.

The duplicate `original/original-src` tree is omitted. Reconstruct it from the
exact tested commit and the retained original source manifest, append-only
test declarations, and hook identities; verify every result against
`qualification/original/isolated-source-expected.json`. The external Cargo
target directory is omitted; the actual executed binaries and their identities
are independently retained. Original outputs and the target remain at the
execution host.

## Scope

This demonstrates the tested same-process State/View model admission and query
behavior. Installed-configuration authority, node tag-24 admission, whole-chain
HIA rewrite completion, and full workspace CI acceptance are all **false**.
The local differential run is not a GitHub Actions receipt. Subsequent complete
workspace baseline work remains independently bound to the tested source SHA.
