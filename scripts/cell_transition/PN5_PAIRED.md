# Local PN5 retrieval and repair pairs

This optional reader extends [PN5 receipt accounting](PN5_RECEIPTS.md). It checks whether each of the three registered operators can be excluded as a source for each of two registered Cell versions, with a timely repair after each read. All six pairs must pass along with the original checks.

## Freeze both inputs before the campaign

Retain the project canonical SHA-256 of `registration.json` in independent custody as `REG_PIN`. Put that digest in `pairs.json` under `registration_sha256`. The only other top-level fields are `schema` set to `local-pn5-pairs-v1` and `pairs`, an array of six objects. Independently retain the canonical digest of the completed pair plan as `PAIRS_PIN` before collecting observations. Use `pon_decentralization_audit.canonical_sha256` for both parsed documents. Digests computed after a run cannot establish prior registration.

Each pair has exactly six fields. Use a different scheduled request ID for every leg.

| Field | Meaning |
| --- | --- |
| `lost` | Registered operator listed among the forbidden sources. The read must run on a survivor and use exactly the other two operators as sources. |
| `read` | Scheduled `cell_retrieval` ID. Its manifest selects the version for this pair. |
| `repair` | Scheduled `replica_repair` ID on a registered operator. Schedule it no earlier than the read and start it after or at read completion. Match the manifest, payload digest and byte count. Report complete replicas at all three operators. |
| `ms` | Inclusive limit from the scheduled read time to the terminal repair time, including queueing and any gap. The physical loss time is unknown to this reader. |
| `io` | Inclusive byte limit for the sum of RX and TX on both requests. The same traffic may be counted at both ends. |
| `funding` | Inclusive limit on `funding_units` summed over both requests. |

All limits are nonnegative integers. Pair costs cover only the named requests. Keep other work and failures in the campaign totals.

## Run offline

From the project root with Python 3.10 or newer, set `OBJECTS` to the local receipt object directory and use the two retained digests.

```sh
bash scripts/project-preflight.sh
python3 -B scripts/cell_transition/pn5_paired.py \
  manifest.json observations.jsonl sidecar.json registration.json journal.json pairs.json \
  --registration-sha256 "$REG_PIN" --pairs-sha256 "$PAIRS_PIN" --objects "$OBJECTS"
```

Exit 0 means local arithmetic passed. Exit 2 indicates invalid input or unmet checks. Read `satisfied` against `required` separately from `base.receipt_present_totals`. The synthetic fixture keeps all 49 scheduled requests, with 48 timely successes and one interrupted failure even after reconciliation.

The result remains `HOLD_NO_GO`. Three independent operators, 72 hours of continuous WAN operation, physical loss and actual replica restoration still require independent verification. This check grants no deployment or release authority.
