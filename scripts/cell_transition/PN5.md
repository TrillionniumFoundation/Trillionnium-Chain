# Local PN5 accounting

Use a frozen V4 manifest and its JSONL observations with one local review
sidecar. Run from the repository root. The caller supplies the expected SHA-256
of the canonical profile from an independently retained preregistration.

```sh
python3 -B scripts/cell_transition/check_pn5.py manifest.json rows.jsonl sidecar.json --profile-sha256 "$EXPECTED"
python3 -B -m unittest discover -s scripts/cell_transition -p test_check_pn5.py
```

Exit 0 means that these local arithmetic checks passed. Exit 2 denotes
an invalid input or unmet local condition. Every result retains HOLD_NO_GO.
Neither output authenticates a signature or permission, establishes real
independence or elapsed WAN time, nor enables operation.

## Review input

Use schema `local-pn5-review-v1` with exactly three additional keys.
The synthetic fixture in test_check_pn5.py shows the full shape.

- `profile` binds the canonical manifest digest, prerequisite reference
  digests, hosting labels by operator, four-second confirmation cohort IDs
  and three planned pressure windows. Each reference corresponds to a
  documented decision to be verified separately by the holder. Freeze
  the profile before collecting observations.
- `monitoring` lists half-open intervals with an operator, start and end
  Unix milliseconds, and an evidence digest. Each selected operator must
  cover the entire manifest interval without gaps. Monitoring coverage
  alone says nothing about uptime. A compatible triple is checked jointly
  across control, administrator, hosting, failure domain and endpoint.
  Each reported successful repair requires a monitored triple among the
  listed complete replica owners.
- `pressure_observations` binds the nine planned operations to individual
  raw observations. For the three pressure phases, each set of three
  confirmations shares a single 30-second window and needs depth six.
  The ordinary service deadline stays at four seconds. Store incomplete
  observations, raw failures and ambiguous outcomes for separate review.

The repository WAN V4 reader remains responsible for the campaign length,
cohort accounting and manifest rules. This extra report checks declared
labels and cross-references. Independent operators must still authenticate
the enrollment, source receipts, clock evidence, repair data, control,
custody and hosting claims. A single operator with several hosts does not
satisfy those criteria.
