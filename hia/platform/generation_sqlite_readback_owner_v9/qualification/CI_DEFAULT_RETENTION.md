# CI default evidence retention

The new unittest was executed with a fresh RUNNER_TEMP and without either
dedicated evidence environment variable. It retained its complete normal result
under RUNNER_TEMP/hia-observations/generation-sqlite-readback-owner-v9.
The v8 and v9 tests ran serially and actually passed 36 and 76 native calls.
ci-retention01/driver contains the unchanged unittest streams and command
receipts; ci-retention01/normal contains unchanged raw normal evidence.

Only the new evidence-directory selection was changed, together with v9's
binding metadata for the changed v8 entrypoint. A dedicated nonempty environment
variable has priority; without it, RUNNER_TEMP chooses the uploader directory.
Without a runner, mkdtemp retains local evidence. TemporaryDirectory cleanup is
not used. Frozen HIA, original reference/comparison rules and budgets remain
unchanged. The exact before/after source delta and qualified source capsule are
retained. The prior sealed archives and first normal receipts are not rewritten.

The git-ready index maps only evidence whose original whitespace Git rejects
to lossless xz members. Decode those members and verify original length/SHA256
to recover their original paths. This packaging does not alter evidence bytes.
Large executable images remain in their original owned build directories and
are separately identified; copied receipts are not a reusable provider build.
