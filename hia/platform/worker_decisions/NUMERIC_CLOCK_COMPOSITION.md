# Numeric, clock and task-state composition

This is the ninth-generation composition entry. It selects both ordinary Worker
features, `worker-decisions-candidate,worker-task-state-candidate`, with both
`TRNM_WORKER_DECISIONS_PROFILE=selfhost` and
`TRNM_WORKER_TASK_STATE_PROFILE=selfhost`.

The executable must contain all eight pure decision objects, the task-state
object and the two separate clock objects. The verifier compares complete
native text, executable file mappings and the three actual clock call edges.
The pure library retains its zero-import and zero-relocation contract. The
clock platform adapter has its separately declared operating-system edges.

The entry is
[`qualify_clock_composition_v2.py`](qualify_clock_composition_v2.py). Its report
schema is `trnm.worker-decisions-numeric-clock-state-composition.v2`. It requires
an actual published report with schema
`trnm.worker-decisions-numeric-clock-consumer-qualification.v2`, a reviewed
report SHA256, the real published commit and the original clock native receipt.
The published checkout must be clean and every source in that ordinary report
must match. A private test result cannot stand in for the published reference.

## Exact native identities

| Input | Bytes | SHA256 |
| --- | ---: | --- |
| Eight-object decisions archive | 155602 | `498786a57ffe76523fc1193630125d7354775d33250db96a49f5a24b4cbfea1a` |
| Task-state archive | 5006 | `35032eac69ec1de97556e53bbbfd2821f3cd7e8581308b91eba9d3eb91b15786` |
| Separate clock archive | 8992 | `db6018ba7491f6fe02496a3c04e1f26b895f5d97b97de42ac6d75f70b0a03704` |

The actual Cargo archive names are
`libtrnm_worker_decisions_hia_498786a57ffe7652.a`,
`libtrnm_worker_task_state_hia.a` and
`libtrnm_worker_clock_hia_db6018ba7491f6fe.a`. Both package-specific build events
must select their exact declared cfgs and those three archives in the private
Cargo output directory. Missing, additional or differently named archives fail.

The pure role roster is exactly `model_output`, `assigned_eligibility`,
`adapter_retry_policy`, `workflow_templates`, `adapter_error_truncate_v2`,
`ack_flush_verdict`, `adapter_terminal_strip` and `adapter_retry_config_v2`.
The original five emitted objects and their historical manifest remain pinned.
The complete numeric original declaration/caller binding must also equal the
binding in the formal ordinary reference.

## Execution required for a composition result

The verifier builds the real ordinary Worker and all three original test
artifacts with the two features together. Each discovered test roster must
equal the full selected roster from the published reference, including all
three numeric configuration comparisons and the three task-identity directory
sync regressions. It then executes every case without
filtering, the original 25 normal CLI processes and all 52 original clock
observations. Both formal clock profiles must agree with every composed value
or panic payload and with exactly one clock acquisition per observation.

Strict Clippy and workspace formatting remain required. Source, native input,
reference and clean-HEAD checks bracket the interval. The original internal
eight-thread journal test and its 500 ms deadline are unchanged. Failed
intervals remain failed and are kept separately.

### Journal source revision and complete test rosters

This report version includes the task-identity directory-sync revision. The
snapshot guard covers the temporary file write, file sync, rename, identity
validation and opening the parent directory. The guard is released before
syncing that directory. Each caller still waits for its own directory sync and
receives its own error. The original concurrent allocation test retains all
eight threads and its 500 ms deadline.

The complete ordinary reference must execute 406 default Worker tests, 415
selected Worker tests and four five-case integration suites: 841 tests in total.
The composed profile must execute the same 415 selected Worker tests and the
two five-case integrations: 425 tests. These are required rosters for this
source revision, not a claim that a new interval has already passed. The three
new tests are normal members of both Worker profiles:

- `worker_journal::task_identity_directory_sync_tests::later_identity_finishes_while_prior_directory_sync_is_pending`
- `worker_journal::task_identity_directory_sync_tests::prior_directory_sync_error_propagates_after_later_success`
- `worker_journal::task_identity_directory_sync_tests::rename_error_keeps_the_original_target_and_releases_the_guard`

The report binds the actual 17,316-byte journal input with SHA256
`ad9d72872e44e5a04a84581584eed4506f0ddd2429716689c57f7a975385facc`, the exact
reader, the unchanged 9,343-byte prefix and the recovered 11,258-byte original
with SHA256
`7a9cb50d12fdfbffcf990cb8cbd896e4c1888d60226a64f9c0681bca47193d08`.
[`worker_journal_original_v2.py`](../../tests/worker_journal_original_v2.py)
accepts only the two declared complete source versions and explicitly reverses
the admitted change. It does not relax an old whole-file hash or substitute the
new implementation for an original observer. The current qualifier requires
the new input and an applied projection; its ordinary and composed bindings
must be identical.

Both current native source manifests explicitly include the raw journal and
that reader. This is added source coverage: the previous native manifests did
not include the journal. The eight decision objects, two clock objects and
their complete archives must remain byte-identical to the values above. The
larger ordinary source snapshot binds the active journal, reader and executing
qualification helpers without omitting the previous sources.

The four failed formal intervals from the earlier 565-source ninth revision
remain separate failed observations. The three diagnostic executions retain
their original context and cannot replace a formal interval. A qualification
of this journal revision must retain those histories and execute its complete
new source roster; it cannot relabel an earlier failure as a pass.

The twelve evidence-integrity controls include the previous eleven state,
clock and selection controls, plus a byte change at the end of the full
numeric configuration text. Corrupted images are inspected in memory and are
never executed. These controls do not substitute for the complete ordinary
execution or the original CLI flows.

Run from a clean checkout of the real published ninth commit:

```bash
python3 -B -m hia.platform.worker_decisions.qualify_clock_composition_v2 \
  --output "$COMPOSITION_OUTPUT" \
  --target-dir "$COMPOSITION_TARGET" \
  --temporary-dir "$COMPOSITION_TMP" \
  --reference-qualification "$FORMAL_NINTH_QUALIFICATION" \
  --reference-report-sha256 "$FORMAL_NINTH_REPORT_SHA256" \
  --reference-commit "$PUBLISHED_NINTH_COMMIT" \
  --reference-clock-native "$FORMAL_NINTH_CLOCK_NATIVE"
```

These are explicit input placeholders. Creating this entry or passing its
parser controls does not claim that the ninth composition has been executed.
A successful actual interval must be published with its source-bound evidence.

## Retaining the eighth tests without changing their meaning

The original
[`qualify_clock_composition.py`](qualify_clock_composition.py) remains exactly
36,878 bytes with SHA256
`779204c5b88c1515548dab2ef5bca9eced2d86d32693bea976a4c708b5532a68`.
Its exact seven-pure-owner and eighth-report assertions still reject the ninth
context. The fifth roster and earlier verifier remain unchanged too.

The two classes and all nine original method identities in
[`test_worker_clock_composition.py`](../../tests/test_worker_clock_composition.py)
remain discoverable. Each method calls
[`worker_clock_composition_context.py`](../../tests/worker_clock_composition_context.py),
which runs that same original method in a separate Python process against the
published eighth source snapshot. There is no skip, current-module substitution
or count-only success. The adapter requires the exact single verbose method ID,
one executed test, exit zero and no skipped or unexpected-success result.

The historical inputs are the three files under
[`worker-clock-state-composition-20261219`](../../qualification/worker-clock-state-composition-20261219/report.json),
published by commit `ff420320b9eff08d343a00f651722eb3c4fc9b57`. Their 577 source
blobs belong to the actual qualified commit
`674ad3bda9a25a7331a5ba5ad1074cbcfcb9c1a1`:

| Artifact | Bytes | SHA256 |
| --- | ---: | --- |
| `report.json` | 33692 | `8a873ecfbc7891f4b64146a190a0b1e2466c4c5e44fe06fcbb251d2e8ebf259d` |
| `members.json` | 465122 | `897f4773dab7155bc3de57011ae415029578a36a37afa4a8948db583462df772` |
| `evidence.tar.xz` | 15741708 | `d4075d96457101a502ed71ec9927105ffbb782fafa1ae1e896df8510058b6c43` |

Only the archive's 577 `source/` files are materialized. The complete artifact
checksums, archive member roster, source SHA256 values, Git blob identities,
regular modes and original nine-method AST roster are checked. Source write
permissions are removed. The entire snapshot is checked before the interval,
before and after each child invocation, and at the end; extra paths, aliases,
byte changes or mode changes fail. The published artifacts are checked again
at the end. One module interval can share this verified snapshot. Each child
still executes independently, with current profile and Python-path overrides
removed from its environment.

The temporary evidence directory retains the complete source map, original
Git blob map, command, stdout, stderr and per-case receipt. Successful and
failed child observations remain distinguishable. The historical result is
explicitly labelled as the eighth context, and never as a ninth Worker result.
Set the test process's standard `TMPDIR` to an existing canonical external
evidence directory to collect these journals. Each module interval creates a
new `trnm-clock8-original-controls-*` child with full source-before/source-after
maps and nine independent per-method command and stream directories.

The current controls are
[`test_worker_numeric_clock_composition.py`](../../tests/test_worker_numeric_clock_composition.py).
Its 19 controls check the ninth roster and archive parser, refusal of the ninth context by
the retained verifier, the retained result parser and immutable snapshot
checks, exact current/original journal binding, the three shared journal
regressions and both native source maps. The separate
[`test_worker_journal_original_v2.py`](../../tests/test_worker_journal_original_v2.py)
contains 12 source-recovery controls. The modules retain the `test_worker_`
prefix and are routed through the
actual source-bound `general-worker` CI partition. The three historical
artifacts must be present in an exported qualification fixture; the adapter
performs no network fetch and does not accept a replacement fixture.
