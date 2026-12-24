# Ordinary Worker audit-index validation

The selected ordinary Worker routes audit-index validation through HIA while
preserving the original record contract, compatibility behavior, I/O ordering
and input limits. Actual execution occurred on desktop; ai395 contains
byte-verified mirrors with original desktop report paths preserved.

Final v12 qualification passed 875 Rust executions (407 default + 448 selected
unit tests + 20 integration tests), both strict Clippy profiles, original
workspace formatting, 62 exact ELF refusals, 16 retained audit CLI calls and
104 clock observations. Additional actual CLI passed 126 successes and
82 exact refusals. Ten build profiles contain one selected success, one
unselected success and eight exact configuration refusals. Prevalidation
passed 117 source guards and 40 native/CLI oracle tests.

All 672 reviewed source inputs bind exact captured bytes to Git blobs.
There are 27 native decision objects, with 26 ordinary and 27 unit symbols.
The prior 26 decision objects and both clock objects/archive are unchanged.

## Retained environment failures

The first desktop qualification remains FAIL: locked/offline metadata could
not resolve anstyle-wincon 3.0.11 before Worker tests ran. The actual cache
metadata and an explicitly identified recovery note are included. Any rebuilt
handoff has its own identity and is not claimed to be the unavailable former
local handoff.

The second qualification remains FAIL: its 875 Rust executions and 62 ELF
controls passed, but formatting could not read the sparse-omitted tracked
tests/fuzz/fuzz_targets/support/work_certificate.rs. Recovery restored that
existing Git blob and reran the original formatting command; qualified
sources/tests remained unchanged. A fresh complete qualifier established
final acceptance. Neither failed report was relabeled.

## Fixed evidence

- [cli-formal-binding.json](cli-formal-binding.json): fixed original report or explicitly identified derived binding.
- [cli.json](cli.json): fixed original report or explicitly identified derived binding.
- [desktop-cache-metadata.json](desktop-cache-metadata.json): fixed original report or explicitly identified derived binding.
- [desktop-cache-recovery.json](desktop-cache-recovery.json): fixed original report or explicitly identified derived binding.
- [desktop-format-recovery.json](desktop-format-recovery.json): fixed original report or explicitly identified derived binding.
- [desktop-installation.json](desktop-installation.json): fixed original report or explicitly identified derived binding.
- [desktop-mirror-receipt.json](desktop-mirror-receipt.json): fixed original report or explicitly identified derived binding.
- [migration.json](migration.json): fixed original report or explicitly identified derived binding.
- [native-installation.json](native-installation.json): fixed original report or explicitly identified derived binding.
- [prevalidation.json](prevalidation.json): fixed original report or explicitly identified derived binding.
- [profiles-formal-binding.json](profiles-formal-binding.json): fixed original report or explicitly identified derived binding.
- [profiles.json](profiles.json): fixed original report or explicitly identified derived binding.
- [qualification-first-failed.json](qualification-first-failed.json): fixed original report or explicitly identified derived binding.
- [qualification-recovery-binding.json](qualification-recovery-binding.json): fixed original report or explicitly identified derived binding.
- [qualification-second-failed.json](qualification-second-failed.json): fixed original report or explicitly identified derived binding.
- [qualification.json](qualification.json): fixed original report or explicitly identified derived binding.
- [source-index-binding.json](source-index-binding.json): fixed original report or explicitly identified derived binding.

- [integrity-controls.json](integrity-controls.json): original ELF refusals.
- [report.json](report.json): publication scope and original report identities.
- [evidence-manifest.json](evidence-manifest.json): all files here except itself.

Complete raw archives, commands, artifacts and runtime metadata remain in
independent evidence directories for a later evidence publication. This
commit does not claim to include them. The tenth raw archive remains separate.

Whole Worker, whole chain, production activation and package retirement remain
unaccepted. All nine global gates remain OPEN, no legacy package is retired,
and eight workers / the 500 ms journal lock deadline are unchanged.

See the [Worker decisions overview](../../platform/worker_decisions/README.md).
