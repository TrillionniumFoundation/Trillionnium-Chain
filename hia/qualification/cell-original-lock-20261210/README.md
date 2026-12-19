# Original Cell fixture dependency closure

The Cell original-function oracle now projects the authenticated original Cargo.lock
instead of resolving a new historical graph against today's registry. Every retained
registry version and checksum is unchanged. The fixture requests SHA2 default
features; its single explicitly versioned inactive edge is sha2 0.10.9 to
sha2-asm 0.6.4. Only its four now-unreachable packages are excluded. Actual
offline, locked Cargo builds verify the selected graph without changing its bytes.
Missing, duplicate, unknown or imprecise exclusions fail closed. A necessary-edge
removal is also retained as an actual Cargo rejection in the preceding development
observations; these tests do not approve the original dependencies for current use.

The combined run passed all 20 tests in 80.584 seconds (producer 80.842055 seconds).
The remaining full trained-forward caller passed its one test in 86.168 seconds.
Together these execute all eight actual Cell helper callers, the three integer
training modules, source integrity controls, and exact original/native products.
Each run watched 6,618 source files with byte-identical before/after manifests.
Their authenticated manifests are retained compressed as sources.json.xz.
The eight output proof JSON files and complete test/preflight streams are retained.

Original Rust tree 738781c06b435f19267409b39bbda6eefcc90ca3 and original Cargo.lock
SHA256 6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f
remain unchanged. These runs bind their recorded source maps and changed code,
not a later commit's hosted CI. The sole-plan update and its reviewed PQ blob
binding are publication metadata added after the source-stable test runs.

All nine whole-project gates remain open; all 26 original packages remain and
none is retired. Existing supply-chain failures need a separately qualified
dependency migration. No security waiver, runtime activation or whole-chain
replacement is asserted.
