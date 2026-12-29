# Offline linked service observations

The tool reads a preregistered cohort and normalized receipts. It follows one job across delivery, replay, quality, finalization and independent use. It never runs the producer or consumer, changes a ledger or awards credit. All examples use synthetic data.

```sh
python3 -ISBO test_completion_window.py
python3 -ISBO completion_window.py cohort.json receipts.jsonl
python3 -ISBO completion_window.py cohort.json receipts.jsonl --sources source_documents
```

Python 3.10 or later, standard library only. The in-process interface is `evaluate(plan, entries, sources=None)`, where entries is an iterable of envelopes and sources an optional pathlib.Path.

## Cohort and identity

Use a single recorded clock in integer nanoseconds for admission, event and first observation times. The intended denominator is the full declared admission interval [start_ns, end_ns). Count each admitted job at most once. Jobs started earlier are outside this cohort. This is a finite-cohort measure and does not estimate steady-state capacity. The following example numbers are fictional.

```json
{
  "schema": "service-window-v1",
  "clock": "simulation",
  "start_ns": 2,
  "end_ns": 12,
  "as_of_ns": 16,
  "complete_before_ns": 12,
  "roster_complete": true,
  "jobs": [{
    "submitted_ns": 3,
    "identity": {
      "job_id": "toy-1",
      "generation": 3,
      "artifact_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "policy_id": "rule-1",
      "consumer_id": "reader"
    }
  }]
}
```

Require one admission per job_id. Copy all five identity fields unchanged into every statement. A retry keeps the identity, while a new generation requires a new job. Sharing a model digest, clock, host or consumer alone is insufficient. Predeclare the artifact representation, policy, consumer and mapping to the clock. Keep unlinked legacy observations separate when a trusted binding is unavailable.

## Envelopes

Each line of the receipt stream is one JSON object with `seen_ns`, `source_sha256`, `path` and `statement`. Every statement contains exactly `identity`, `clock`, `event_ns`, `receipt_id`, `kind`, `outcome` and the links below. Identifiers are immutable strings, unique across the run. The stage outcomes are prerequisites supplied by upstream receipt readers.

|Kind|Required outcome|Additional fields|
|---|---|---|
|D|delivered|none|
|R|replayed|delivery_id|
|Q|quality_passed|delivery_id, replay_id|
|F|finalized|delivery_id, replay_id|
|U|independent_first_use|delivery_id, replay_id|

A source document may hold a single normalized statement or a collection. The path is a list of object keys and array indexes such as `["records",2]` or `[]` at the root. For source verification, store the original document bytes as `<lowercase sha256>.json` in the supplied directory. The tool recomputes the digest and compares the selected statement. With no directory, the links are declarations only. This checks provenance consistency, without proving that a signer, authority or consumer is independent, that the clock is calibrated, or that the actions occurred. Retain original evidence, prior validation, clock mappings and completeness attestations separately. Never promote a local read, a prediction, an adoption decision or a confirmation without finality into a missing stage. The executable test `test_cli_source_links` creates a complete synthetic source and input files and exercises the command end to end.

## Rules and interpretation

A replay must identify one delivery. Three subsequent receipts must each refer to that exact delivery and replay pair. Their event times can tie and their order can vary. Require admission ≤ D ≤ R ≤ each of Q, F and U. A qualifying path completes at its last event. The earliest completed path wins, so multiple successful attempts count once. Distinct incomplete attempts cannot pool stages. For incomplete jobs, the displayed path maximizes observed stages and then minimizes the last event time and receipt identifiers. Its missing list refers only to that path.

The snapshot includes envelopes with seen_ns strictly below as_of_ns. For repeated reports of the same receipt, use the earliest sighting. An event strictly before the deadline that arrived later may complete the original cohort in an updated snapshot. An event at or beyond end_ns cannot count. The status late indicates an observed post-deadline path without a timely completion after coverage of the entire window. An uncovered job without a witnessed timely path is censored even if a later path exists. Replaying the same snapshot does not mutate earlier results.

The upstream completeness watermark complete_before_ns asserts that all events with times strictly before that point have been collected across required sources. Derive it conservatively from their common coverage. Missing input is not evidence of zero throughput. Without a full watermark, the upper count is the registered roster size when complete. With an incomplete roster the upper bound is unknown. The exact rate remains null unless both conditions hold. Otherwise the finite-cohort rate is the exact rational count times 1,000,000,000 divided by interval length. All rates are diagnostic. The tool emits no production eligibility, settlement, network-capacity claim or independent verification verdict.
