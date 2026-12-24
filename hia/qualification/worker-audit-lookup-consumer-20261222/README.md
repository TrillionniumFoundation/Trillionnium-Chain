# Ordinary Worker audit lookup

The selected ordinary Worker routes audit lookup through HIA while
preserving the original record contract, compatibility behavior, I/O ordering
and input limits. Actual execution occurred on desktop; ai395 contains
byte-verified mirrors with original desktop report paths preserved.

Final v13 qualification passed 879 Rust executions (407 default + 452 selected
unit tests + 20 integration tests), both strict Clippy profiles, original
workspace formatting, 65 exact ELF refusals, 16 retained audit CLI calls and
104 clock observations. Additional actual CLI passed 306 successes and
130 exact refusals. Ten build profiles contain one selected success, one
unselected success and eight exact configuration refusals. Prevalidation
passed 126 source guards and 59 native/CLI oracle tests.

All 682 reviewed source inputs bind exact captured bytes to Git blobs.
There are 28 native decision objects, with 27 ordinary and 28 unit symbols.
The prior 27 decision objects and both clock objects/archive are unchanged.

## Execution provenance

The isolated desktop parent is the exact eleventh commit. Original report
bytes and absolute desktop paths are preserved. The first full run remains
FAIL: the original eight-thread task-identity test encountered the unchanged
500 ms journal-lock deadline. The first diagnostic setup failed before tests;
its original report is retained. A later bounded diagnostic ran the same
original case once in each frozen default and selected executable and passed.
The final second full qualification passed with all source/native/clock input
snapshots and the ten actual executable images byte-identical to the first
full run. This is a complete requalification with identical inputs, not a
claimed fix or an established cause of the original timeout. No source, test,
deadline or quota policy was changed. The independent source/Cargo review
also confirms that neither batch selects worker_task_state_hia.

## Fixed evidence

- [cli-formal-binding.json](cli-formal-binding.json): fixed original report or explicitly identified derived binding.
- [cli.json](cli.json): fixed original report or explicitly identified derived binding.
- [desktop-installation.json](desktop-installation.json): fixed original report or explicitly identified derived binding.
- [desktop-mirror-receipt.json](desktop-mirror-receipt.json): fixed original report or explicitly identified derived binding.
- [desktop-parent-isolation.json](desktop-parent-isolation.json): fixed original report or explicitly identified derived binding.
- [journal-cargo-selection.json](journal-cargo-selection.json): fixed original report or explicitly identified derived binding.
- [journal-diagnostic-r2.json](journal-diagnostic-r2.json): fixed original report or explicitly identified derived binding.
- [journal-diagnostic-setup-failed-r1.json](journal-diagnostic-setup-failed-r1.json): fixed original report or explicitly identified derived binding.
- [journal-recovery.json](journal-recovery.json): fixed original report or explicitly identified derived binding.
- [journal-source-observations.json](journal-source-observations.json): fixed original report or explicitly identified derived binding.
- [journal-source-review.json](journal-source-review.json): fixed original report or explicitly identified derived binding.
- [migration.json](migration.json): fixed original report or explicitly identified derived binding.
- [native-installation.json](native-installation.json): fixed original report or explicitly identified derived binding.
- [prevalidation.json](prevalidation.json): fixed original report or explicitly identified derived binding.
- [profiles-formal-binding.json](profiles-formal-binding.json): fixed original report or explicitly identified derived binding.
- [profiles.json](profiles.json): fixed original report or explicitly identified derived binding.
- [qualification-failed-r1.json](qualification-failed-r1.json): fixed original report or explicitly identified derived binding.
- [qualification-recovery-binding.json](qualification-recovery-binding.json): fixed original report or explicitly identified derived binding.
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
