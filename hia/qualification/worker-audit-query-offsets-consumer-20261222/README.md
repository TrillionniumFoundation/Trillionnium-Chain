# Ordinary Worker audit query-offsets

The selected ordinary Worker routes audit query-offsets through HIA while
preserving the original record contract, compatibility behavior, I/O ordering
and input limits. Actual execution occurred on desktop; ai395 contains
byte-verified mirrors with original desktop report paths preserved.

Final v14 qualification passed 883 Rust executions (407 default + 456 selected
unit tests + 20 integration tests), both strict Clippy profiles, original
workspace formatting, 68 exact ELF refusals, 16 retained audit CLI calls and
104 clock observations. Additional actual CLI passed 306 successes and
130 exact refusals. Ten build profiles contain one selected success, one
unselected success and eight exact configuration refusals. Prevalidation
passed 135 source guards and 67 native/CLI oracle tests.

All 692 reviewed source inputs bind exact captured bytes to Git blobs.
There are 29 native decision objects, with 28 ordinary and 29 unit symbols.
The prior 28 decision objects and both clock objects/archive are unchanged.

## Execution provenance

The isolated desktop parent is the exact twelfth commit. Original report
bytes and absolute desktop paths are preserved. Any separately retained
failed run keeps its original FAIL label.

The first ai395 parent preparation failed while reading missing mirrored parent
evidence. The fixed original archive restored only missing files, followed by
an independent parent/source/index reconciliation. Both the original failed
status and the new recovery reports are retained below. The disappearance
cause remains unknown; these preparation/transport checks are not Rust or
native qualification, and old reports have not been relabeled.

## Fixed evidence

- [cli-formal-binding.json](cli-formal-binding.json): fixed original report or explicitly identified derived binding.
- [cli.json](cli.json): fixed original report or explicitly identified derived binding.
- [desktop-installation.json](desktop-installation.json): fixed original report or explicitly identified derived binding.
- [desktop-mirror-receipt.json](desktop-mirror-receipt.json): fixed original report or explicitly identified derived binding.
- [desktop-parent-isolation.json](desktop-parent-isolation.json): fixed original report or explicitly identified derived binding.
- [migration.json](migration.json): fixed original report or explicitly identified derived binding.
- [native-installation.json](native-installation.json): fixed original report or explicitly identified derived binding.
- [parent-mirror-recovery.json](parent-mirror-recovery.json): fixed original report or explicitly identified derived binding.
- [parent-preparation-failed-status.json](parent-preparation-failed-status.json): fixed original report or explicitly identified derived binding.
- [parent-preparation-recovery.json](parent-preparation-recovery.json): fixed original report or explicitly identified derived binding.
- [prevalidation.json](prevalidation.json): fixed original report or explicitly identified derived binding.
- [profiles-formal-binding.json](profiles-formal-binding.json): fixed original report or explicitly identified derived binding.
- [profiles.json](profiles.json): fixed original report or explicitly identified derived binding.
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
