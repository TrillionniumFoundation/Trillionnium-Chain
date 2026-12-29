# Local byte comparison for the seven historical evidence packages

The public diagnostic checks 721 manifest entries. At the pinned declaration it sees 673 matching files and 48 published derivatives. Each derivative maps to a distinct original digest in the public redaction index. The public checkout cannot establish equality with those 48 originals.

## Procedure for the custodian

Use a trusted checkout and a separate, quiescent, read-only Unix snapshot already held by the custodian. Set ORIGINALS_ROOT to its root directory containing evidence/. Do not bring private material into the public checkout, a pull request or hosted CI. The command reads only the fixed 48 relative paths. No discovery, retrieval, extraction, command execution from the snapshot or publication is performed.

```bash
python3 -B scripts/ci/check_original_receipt_bytes.py --snapshot "$ORIGINALS_ROOT"
```

The JSON contains counts and public pins. It omits private names, locations, file contents and newly calculated digests. A complete comparison can include missing files. Examine both the exit code and the counts.

| Exit | Meaning |
|---:|---|
| 0 | All 48 digest comparisons matched the original claims at this snapshot |
| 2 | The comparison could not run reliably. No partial counts are returned |
| 3 | At least one expected original was absent, a published copy, or different |

A local match supplies a byte comparison only. The result is unsigned and cannot prove the snapshot's origin, independent review, the historical execution or current runtime qualification. The original public gate stays unchanged. Do not publish private data to make it pass.

## Reproduce locally without private inputs

```bash
python3 -B scripts/ci/test_check_original_receipt_bytes.py -v
python3 -B scripts/ci/test_diagnose_public_receipts.py -v
status=0
python3 -B scripts/ci/check_original_receipt_bytes.py --snapshot "$PWD" || status=$?
test "$status" = 3
```

The public checkout should return 48 public copies. The tests also use a disposable directory to exercise complete and partial counts. Only the synthetic fixture has a full match. It carries no qualification.
