# Ordinary Oracle policy, snapshot guards and deviation

The private HIA implementation passed 4,016 ordinary Rust test executions,
24 scalar Rust tests and 32 strict Clippy profiles, retaining 64 complete Cargo
executables and four scalar executables. The deviation scalar test made 373,520
native calls; the retained snapshot test made 23,510. Each ordinary profile
retains the original 118-test roster. All 16,171 source files stayed unchanged.

The qualified private revision is
`88d2c5c46566c1d20c4ed84f41fe7043364aed71`. Its 51-file patch was checked against
`76b1501f93ad219d105696b381bd338289f99e38`, preserving the 74 current CI, Worker
and Node changes.

- [Controller](ordinary-controller.json) preserves command and source intervals.
- [Complete qualification](ordinary-qualification.json.gz) preserves all nested
  test, Clippy, loader, profile, linkage and executable observations.
- [Source changes](candidate-source-changes.json) fixes the complete patch.
- [Complete archive](complete-archive.json) identifies the retained 1,164,676,201
  byte archive with 28,057 members, full source, full executables, raw streams,
  temporary-ownership review and earlier failures.

The combined integration requires fresh affected publications and committed
controls. Whole-Oracle and whole-chain completion, physical ARM64 qualification
and production activation remain open.
