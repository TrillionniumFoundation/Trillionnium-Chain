# Funded process-control protocol follow-up

Date: 2026-12-04. Parent source: `4862b0938245bdb1f0be1dfc8248c6f2975187cf`.

## Observed failure

The original [paired-contracts job](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47365437583/job/145153863193)
ran 173 methods in 13.766 seconds and returned four errors. Its process-control
PAYLOAD emitted REQUEST and a shallow RESULT but no per-arm END or row files.
The newly required `paired_performance` call therefore correctly refused the
outputs before COST or DELIVERY publication. The complete original hosted log
is preserved as `ci-47365437583-job-145153863193.log.gz`.

## Change

Only `scripts/test_dev_funded_owned_evaluation.py` changes executable behavior.
The real forked children now write complete PID-bound per-arm rows and END
receipts. Their structural templates come from the unchanged original Circuit
archive and are included in the byte-pinned synthetic evaluator package. The
receipt verifier is explicitly `engineering_process_control/1`, not the original
JSON answer verifier; all rows remain `answers_regraded=false`, the result is
`actual_model_executed=false`, and the claimed future gain is zero. The source
templates are never presented as newly executed model generations.

The actual `unshare`, owned collector, raw wait4, pidfd, process reaping, sibling
isolation, CPU limit and original wall deadline are retained. No production
validator or authorization check is stubbed or relaxed. The new malformed-row
control changes the task digest and recomputes the row/END commitments: the
owned worker really reaches COMPLETED, is reaped and consumes CPU, while the
semantic check still refuses to create either settlement input.

## Validation and retained failures

- The four originally failing methods and the new negative control pass through
  the real Linux process path: 5 methods in 4.245 seconds. These overlap the full
  suite below and are not additional unique coverage.
- The first local full discovery runs 174 methods with one missing-fixture error
  and no skips. Its source inventory is unchanged. The original ZIP had not been
  materialized in the sparse checkout; its contents and expected digest were
  not altered. `full-controls.*` preserve this failure.
- Restore Git blob `256a277af498026e5ec280456653f0e83be839d9` from the original
  Actions artifact `15440577819` of run `46548517991`, after checking size
  3,575,541 and SHA-256
  `b79a22cab23b7a764c6b95f65c8c42ecf8e6d05df190fab13373e014f7a633eb`.
  The archive remains a read-only historical fixture; there is no new successful
  substitute or skipped historical control.
- The same original command, `python3 -B -m unittest discover -s scripts -p
  'test_dev_*.py' -v`, then passes **174 methods, zero failures, zero errors and
  zero skips**. Test execution is 26.083 seconds; the subprocess wrapper measures
  26.409548791 seconds. `restored-controls.*` retain logs, exact scoped source
  hashes and their before/after equality.
- Independent source review checks six production files and five original
  archive templates: all eleven are byte-identical to the parent commit. The
  full module and embedded PAYLOAD parse. The review is included; it does not
  claim an additional test execution.
  The review files carry an `independent-` prefix here; `REVIEWED.diff` is
  gzip-wrapped without changing its original bytes, so patch context whitespace
  remains intact. The original independent manifest identifies the decoded files.

`owned_control_records.tar.xz` retains the new funded control records and their
generated evaluator source, with a member manifest. It excludes symlinks,
installed venv directories and the already retained original f311 archive
extraction. Those exclusions are explicit and do not establish executable or
dependency closure. Complete original stdout/stderr and source metadata remain
alongside the archive. All other development controls are covered by their
complete suite log, not relabeled as funded executions.

The final 18 current-source reader controls and three execution-owner pin
controls pass together: **21/21 in 0.108 seconds**, without skips. These overlap
the original control roster and are not a further 21 unique development methods.
`final-owner-controls.*` retain the complete output.

The development plan and its existing PQ correspondence row are rebound to the
reviewed documentation. Frozen PQ inputs, HOLD and qualification flags remain
unchanged. New hosted checks still have to execute on the published follow-up
source; local engineering controls do not certify a release, full-pipeline cost,
real student benefit, native settlement or consensus credit.
