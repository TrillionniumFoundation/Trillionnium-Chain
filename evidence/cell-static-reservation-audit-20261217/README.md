# Static reservation audit evidence — 2026-12-17

This directory archives a new mathematical follow-up. It does not replace, overwrite, or extend the qualification scope of `cell-deadline-capacity-audit-20261217`.

## Original observation

Python 3.12.16, Linux x86_64, local CPU and standard library. The original campaign completed in 9.175181439 seconds with exit zero. It did not use the network, execute a model, validate physical service guarantees, implement an adaptive scheduler, or grant production DA qualification.

| Artifact | Meaning |
|---|---|
| `static_campaign_result.json` | Original counts, source hashes, environment, timing and preserved-file hashes |
| `static_comparisons.jsonl.gz` | All 68,864 deterministic per-instance comparison records |
| `example_readback.json` | All 27 original counterexample plans and their failure witnesses, plus resource constructions |
| `artifact_readback.json` | Original retained-record/hash/count readback |
| `independent_math_review.json` | Independent review of the stated mathematics, not an independent execution claim |
| `original_static_reservation_theorem_ZH.md` | Exact original report bytes before publication instructions were appended |
| `original-artifact-index.json` | Exact original directory index; its names refer to the original audit directory layout |

The original index lists source names that are now preserved byte-for-byte in `formal/cell-static-reservation-v1/`. It is historical provenance and is not silently rebased into a new index. The publication candidate manifest provides the old-to-new path mapping and hashes.

## Results and limits

The 68,864 unique instances yield 8,054 statically feasible cases and 8,409 cases feasible after separately choosing a plan for each known failure: 355 strict quantifier gaps. Every instance compares the complete solution sets. There are 1,469,664 candidate-plan evaluations and 436,764 capacity-valid plan evaluations across instances; these are not global unique plan counts. Nine invalid inputs are refused; auxiliary y constraints have 230 example-plan comparisons.

Sequential JSONL SHA-256: `247919365ad123bff3e97abf6afdfba47970bb7a1775eb2825eeadb633ee417a`.

Compressed record SHA-256: `de43fd9d70fbb05d1ae0f2c9852001ac5c72ef76a29bb8be3fc92a4666dd94cf`.

The exact result concerns fixed coherent MDS rows, equal complete shards, static reservations, jointly guaranteed capacity and a fixed unknown at-most-f complete domain failure set. It does not establish those physical assumptions. The inference from separately feasible offline scenarios to one robust static plan remains invalid; the new theorem characterizes the stronger plan instead.

## Publication wrapper validation

`run_portable_campaign.py` is a separate path adapter, not the original execution source. Any wrapper validation receipt and log describe a new local run with a new output location and a repository-relative preservation set. They are kept distinct from the original result above. The wrapper must reproduce the original record bytes and leave both source studies unchanged.
