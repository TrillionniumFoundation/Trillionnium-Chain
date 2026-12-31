# PNRL1 bounded-input reader V2

The explicit entry `scripts/pon_native_risk_reader_v2.py` reads the retained
PNRL1 risk bank and its run manifest through a bounded descriptor reader. It
preserves the frozen PNRL1 business predicates and the original record format.
The historical files under `formal/` and their original CLI remain unchanged.
The sole development plan continues to govern promotion.

## Entry and report

```bash
python3 scripts/pon_native_risk_reader_v2.py \
  --run /absolute/regular/path/run.json \
  --output /absolute/new/path/checked-v2.json
python3 scripts/test_pon_native_risk_reader_v2.py
```

The report uses `pon-native-risk-reader-v2` and contains the unchanged business
result under `risk_ledger`, the six selected source hashes, and explicit
`historical_cli_modified=false`, `native_execution_performed=false`, and
`qualification=HOLD_NO_GO`. The output is created exclusively. An existing
report is not overwritten. Invalid input returns a nonzero status and does
not produce a successful report.

The callable `read_risk_ledger` retains the original argument names, optional
bank/native checkpoints and returned business fields. `read_run` keeps both
checkpoint bindings and the final expenditure/start-count checks. This permits
the original retained native-reader tests to exercise the versioned API without
changing their assertions or historical source bytes.

The run entry requires a JSON object, two checkpoint objects, and a final-status
object containing bounded integer expenditure and start counts. JSON booleans,
finite floats and numeric strings cannot stand in for integers. A null or absent
checkpoint cannot select the general reader's optional unpinned mode. Each
checkpoint then receives the original complete field, identity and history
checks. Invalid manifest shape is refused before either history is read.
The general `read_risk_ledger` API still permits explicitly optional checkpoints.

## Selected-source and input checks

Six fixed SHA-256 values bind the original risk reader, its four original local
imports and the existing descriptor helper. The risk business functions are
loaded from the verified bytes into a private module instance. Only that
instance receives the new `_read_snapshot` dependency. The adapter never
replaces `sys.modules["native_risk_ledger"]`, changes an already imported
legacy module, or rewrites a historical file. Missing or changed selected
sources refuse; there is no automatic repinning or pathname-read fallback.

Both the bank and run manifest have a 16 MiB byte ceiling. The existing shared
helper uses nonblocking, no-follow file descriptors and checks the leaf and
parent directory identities. The V2 boundary additionally preserves the bank's
single-hard-link rule and compares file identity, size and timestamps before
and after the read. A leaf changed into a FIFO cannot block in ordinary opening;
changed entries, symlink ancestors, oversize files and multiple hard links refuse.
Callers should supply a canonical trusted root with no symlink components; on
macOS `/private/tmp` is a suitable ordinary temporary root.

The original frame length, chain sequence, predecessor hash, exact JSON type,
native terminal, checkpoint, spending and no-refund checks are retained. The
strengthened boundary applies to the bank and run inputs in this explicit
entry. PNOJ1 packet parsing and its source implementation retain their original
scope. A source hash or local file identity supplies no host attestation,
atomic multi-file snapshot, authenticated latest checkpoint or probability law.

## Verification scope

The file-boundary suite contains real local filesystem controls for FIFO and
symlink replacement, inode replacement with identical bytes, growth, shrinkage,
hard links and manifest limits. Its frame fixtures are synthetic parser inputs.
Isolation controls check the old module identity, fixed-source refusal,
checkpoint forwarding, retained status predicates and the V2 report envelope.
Manifest controls cover required checkpoint binding, exact status integer types,
missing fields and structured CLI refusal without creating a successful report.

Historical native output may be replayed by the original assertions against
this new API. Such a replay is a reader regression over the original bytes;
it carries the original execution identity. It does not become a fresh native
execution or close any of the 18 unknown environment inputs or 13 outstanding
PoN proof obligations. All original null probabilities and false production,
finality and execution-authority fields remain in force.
