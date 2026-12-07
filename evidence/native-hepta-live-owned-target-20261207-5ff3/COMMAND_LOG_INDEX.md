# Command and source evidence index

The actual tested source is `1a51f678f476e42da9dfd2628f9bb45bef0d79a5`, tree `85d7c36eb21a69b5a88733b89eaccdd346336eca`. Its API publication `bb7bb98ee78b32122a15c9a4fcaa6906786041c0` has exactly that tree; it was not separately executed. [PUBLICATION.json](PUBLICATION.json) records all six local/remote mappings and full-content readbacks.

## Commands and original output

| Observation | Complete command/exit records | Original output |
| --- | --- | --- |
| First compile, source d06d | [native receipt](native-attempt-01/native-tests.receipt.json) | [compile failure](native-attempt-01/native-tests.log) |
| Driver fix, source c22d | [native receipt](native-attempt-02/native-tests.receipt.json), [Clippy receipt](native-attempt-02/strict-clippy.receipt.json) | [native tests](native-attempt-02/native-tests.log), [strict Clippy rejection](native-attempt-02/strict-clippy.log) |
| Final source 1a51 | [native receipt](native-attempt-03/native-tests.receipt.json), [Clippy receipt](native-attempt-03/strict-clippy.receipt.json), [build receipt](native-attempt-03/binary-build.receipt.json) | [native tests](native-attempt-03/native-tests.log), [strict Clippy](native-attempt-03/strict-clippy.log), [ELF build](native-attempt-03/binary-build.log) |
| First external prepare, rejected hard link | [original receipts](owned-attempt-01/receipts.json) | Per-command stdout/stderr paths and hashes are in the receipt. |
| Final external experiment | [all 24 actual command receipts](owned-attempt-02/receipts.json), [first 15 preserved receipts](owned-attempt-02/receipts-before-resume.json) | Per-command stdout/stderr files are retained beside the receipts. [SUMMARY](owned-attempt-02/SUMMARY.json) records five actual owned native invocations. |
| Source checks and archive | [verification receipts](verification-attempt-01/receipts.json) | [MANIFEST](MANIFEST.json) lists each direct evidence file and hash. |

The two target test suites share retained tests: 40/28/40 must not be added as 108 unique tests. The command-15 reconciliation did not repeat the already executed four workers. All six failed observations and their exact scope are explained in [README](README.md) and [RESULT](RESULT.json).

## Source and runtime identities

[Final source file identities](source-fix-02/SOURCE_MANIFEST.json) correspond to the actual final source. The top-level SOURCE_MANIFEST.json is intentionally the original pre-fix checkpoint. Both correction manifests and logs remain available. The immutable review export on the execution host was created with `git show 1a51:path`, indexed by `/home/qq/hepta-chain-join-5ff3/stage6/live/source-export-1a51/INDEX.json` (SHA256 `979e200043e24398cbbdc8d21cf14214409067ef3f654294bd2506a684248665`). Its original external-execution-pending note predates the separate final runtime summary; it was not rewritten.

The [runtime archive](runtime-evidence.tar.gz) contains 308 original files, including actual SQLite state and rollback fixtures. [RUNTIME_MANIFEST.json](RUNTIME_MANIFEST.json) gives per-member byte counts and hashes. [Original local source history](original-local-source-history.bundle) preserves the source commits, including both initial failures. Native executable bytes remain on the execution host with exact ELF identities in this evidence; they are not embedded in the archive.

The once fence retains the target while only Node/M12 are restored. The trusted local owner, same UID, administrator, kernel, Python standard library and dynamic loader remain assumptions. This evidence grants no independent Evaluation-purpose permission, prospective usefulness, adoption, FinalUse or settlement authority.
