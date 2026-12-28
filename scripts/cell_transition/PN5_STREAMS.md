# Offline PN5 review of separate operator files

Use this optional reader when the original terminal observations arrive as
one JSONL file per scheduled operator. It accepts the same single campaign,
local object directory, manifest, review sidecar, registration, event journal
and six-pair plan as [pn5_paired.py](pn5_paired.py). It writes a report to
stdout. It neither combines different campaigns nor introduces a new wire
or receipt format.

Run the project preflight first. Use Python 3.10+ with the original scripts.
Before the run, independently retain both canonical digests and follow
[PN5_DESIGN.md](PN5_DESIGN.md). For post-run review, substitute actual file
paths and scheduled operator IDs in the following command.

```sh
bash scripts/project-preflight.sh
python3 -BO scripts/cell_transition/pn5_streams.py \
  manifest.json sidecar.json registration.json journal.json pairs.json \
  --registration-sha256 "$REG_PIN" --pairs-sha256 "$PAIRS_PIN" --objects "$OBJECTS" \
  --stream "$A" "$A_JSONL" --stream "$B" "$B_JSONL" --stream "$C" "$C_JSONL"
python3 -BO -m unittest discover -s scripts/cell_transition -p test_pn5_streams.py
```

Supply additional streams for other operators in the frozen manifest. Use
the scheduled operator, not a replica or remote source that served a read.
The original file digests, byte counts and row counts are kept per label.
The combined input byte limit remains 64 MiB. Unknown or repeated labels,
rows assigned to another label, and invalid or duplicate observations cannot
be resolved by picking a preferred copy. An omitted file has a null input.
An empty file retains its own digest. Both preserve the scheduled denominator.
A supplied unreadable path is an input error.

The original reader checks all campaign, window, registration, receipt,
sampling, control, interruption, recovery and pairing rules once over the
whole set. It remains authoritative. The complete result is under
`paired`. Per-operator counts are summed from the existing V4 groups for
both declared rows and rows with available receipt bytes. Every column must
sum to its original total. The original failed request stays failed after
successful recovery. A check of the six pairs may remain pending when the
base checks fail. Keep all service and pressure observations separate.

Exit 0 means local arithmetic passed. Exit 2 denotes bad input or unmet local
checks. The report remains HOLD_NO_GO. Operator labels and SHA-256 references
do not prove origin, custody, independent control, clock provenance, three
physical complete replicas or real WAN duration. Preserve each operator's
original authenticated records and verify them independently. The tests
reuse only the existing in-memory fixture. No campaign is launched.
