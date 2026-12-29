# Public learning completion exports

The [original test](../test_cell_learning_completion_join.py) checks a historical
log digest before it runs. The [published index entry](../../docs/security/public-evidence-redaction-20261224-r004-batch-002.json)
describes a derivative. The log is separate from the 48 public copies in
[seven historical module manifests](check_original_receipt_bytes.md). Together
these two checked scopes have 49 distinct outstanding original byte claims.
Other project scopes have not been counted here.

Run from the repository root with the historical evidence paths present.

    python3 -B scripts/ci/test_diagnose_completion_fixture.py -v
    python3 -B scripts/ci/diagnose_completion_fixture.py

The diagnostic returns 3 on a completed public replay and 2 for a comparison
error. The historical test and production gates are unchanged. The collector
uses the four phase tags and the export kind to locate ten captures. Raw
substring position alone is ambiguous because two pairs of checkpoint
exports repeat across phases. The observed public positions are all 8,435
bytes earlier than the declared original offsets. All 30 emitted files
match, including the two completed checkpoint exports and their reviews.
Only the log digest and capture offsets differ in the derived manifest.
The original positions cannot be verified from this public log.

For a separate local byte count, a custodian can pass
`--snapshot "$ORIGINALS_ROOT"` with the same read-only layout described in
the [custody instructions](check_original_receipt_bytes.md). This checks just
the additional log. Even a local byte match leaves the public replay on hold.
The output never establishes custody, independent use, new execution, training,
settlement, or permission to activate. Keep private material outside Git and CI.
