# Legacy successor arithmetic reuse: component and current-binding evidence

This evidence preserves the narrow native Node candidate based on
`9c1d9e310caf7ce859b374965f4debcd83d78938`. The tested production blob is
`895a4a41f365496b2b9ff19f78702894208407fc`; the final new-test blob is
`3fb919ec4e391220a44138c013b56923f0158f4e`.

The candidate offers already-computed standard Legacy successor material to the
existing bounded arithmetic cache before complete SQL readback. Current State
reads, canonical key/value comparison, roots, callbacks, writer fences, profile
exclusions and resource limits remain. The exercised child readbacks change from
four repeated changed-key updates / a rebuilt tree to checked zero-change reuse.
This mechanism observation is not a service latency or model-training result.

## Actual component observations

- Initial compilation received SIGKILL before tests executed; cause is not
  established as OOM.
- Original production with fixture v1: two executed tests, zero passes.
- Candidate production with exactly the same fixture v1: one pass, one failure
  at an incorrect new cold-recovery oracle.
- The unchanged original cold-publication control, executed from the verified
  original-production test binary: one pass.
- After correcting only the new fixture's final cold-recovery expectation:
  two passes. No new byte-identical final-fixture before run was performed.
- Final grouped regression coverage: 27 distinct passes, comprising two added
  cases and 25 unchanged cases. All original assertions remain.

All successful local Cargo runs retain the original SQLite I/O boundary
`UNQUALIFIED` loader-directory diagnostic. The tests exercise actual ordinary
Node component paths, not complete NativeIoOwner or hosted qualification. Full
committed-source CI, strict Clippy and the original ARM64 four-second confirmation
gate remain separate requirements. The old confirmation failure is preserved.

## Current-binding validation

The complete successor changes 21 existing paths: the two fixed Rust files and
19 reviewed current-binding or documentation paths. Seven real current readers
retain HOLD results, all 319 original affected control methods pass, all 26
workflow literal guards pass, and the original 1,767-path native inventory
passes. The fixed corpus roster remains 131 methods and the declared corpus
remains 2,613 frozen pins plus 34 additions, with 57 current replacements.

[Current-binding validation](BINDING_VALIDATION.md) records the actual unbound
candidate refusals, independent preservation checks, original negative controls
and sparse-input failures. The complete canonical-plan shell stopped at a
missing original M00 specification in the sparse checkout; it is not reported
as passed. Complete committed-source CI and the original four-second gate
remain required. The original component archive below is unchanged.

## Files and identities

- [Complete component review](COMPONENT_REVIEW.md) explains the production change,
  failure history, exact fixture correction, real cases and qualification limits.
- [Formal entry readback](FORMAL_ENTRY_READBACK.md) maps the unchanged original
  hosted workflow, source identity, fixed resource policy and confirmation test.
- [Publication binding review](CURRENT_BINDING_REVIEW.md) identifies exact current
  source-map consumers and the bounded metadata/documentation preparation needed
  before a complete publication. It is retained as the earlier preparation
  review; the later binding report records the implementation and real results.
- [Proposed current identity calculations](PROPOSED_CURRENT_BINDING_IDENTITIES.json)
  retain the read-only field changes and derived hashes for review.
- [Binding evidence archive](binding-evidence.tar.gz), its [manifest](BINDING_MANIFEST.json)
  and [receipt](BINDING_ARCHIVE_RECEIPT.json) preserve the separate 21-path binding
  patch, exact original/final metadata, all current-reader attempts and controls.
- [Component evidence archive](component-evidence.tar.gz) contains original/final
  sources, fixture v1, every attempted native log and receipt, resource observation
  limits, original cold control, format results and toolchain provenance.
- [Archive manifest](COMPONENT_MANIFEST.json) lists its exact member bytes and
  SHA256 values. [Archive receipt](ARCHIVE_RECEIPT.json) records package verification.

The archive is 309,539 bytes, SHA256
`1a218c087448ca303860918572f34007f03099526548fbdf24d08ac1aa3efd0f`, Git blob
`3484301de77ae922666a0ad93e0f004e21a6622c`. All 92 members were decompressed and
matched against the manifest. Large stopped test executables are retained
separately under their own archive receipts; they are not contained in this small
source/log bundle.

The archive records the two-file component experiment. Additional current binding
metadata and documentation in a publication have their own source identities and
acceptance results. They do not retroactively alter those component inputs or
qualify a complete later commit.
