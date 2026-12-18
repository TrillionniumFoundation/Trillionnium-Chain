# Static whole-shard reservations under unknown silent failures

This is a bounded combinatorial research reference. It is not a P2P implementation, physical capacity certificate, adaptive online scheduler, or production DA qualification.

The theorem is in `docs/development/specs/pon/CELL_STATIC_RESERVATION_V1.md`. It assumes a fixed complete dependency closure, coherent pinned MDS codewords, equal whole shards, a fixed unknown set of at most f completely failed domains, and jointly guaranteed service for all reservations. Static infeasibility does not imply impossibility for a different feedback-based online model.

## Frozen source and original observations

These three files preserve the original execution bytes:

| File | SHA-256 |
|---|---|
| `static_capacity_reference.py` | `3e42ea6051f9fb41d7c30d2cadf5420d85e84620e452c5cbb3390c9021145608` |
| `run_static_campaign.py` | `ed9c1c367bbd6b76fe58a6ed6c3f1e4400b7888c420e68998db100ee21c391b7` |
| `preregistration.json` | `d13261e11cd3f7551ed1dc51e0e29e38d782dd04e50430f1627977a8b8463506` |

Original results and all 68,864 comparison records are in `evidence/cell-static-reservation-audit-20261217/`. The original runner preserves scratch paths from that observation; invoke the separate portable wrapper for a checkout at a new location.

## Reproduce from the repository root

Python 3.12 or later, standard library only, no network or package installation:

```bash
python formal/cell-static-reservation-v1/run_portable_campaign.py --output /tmp/cell-static-reservation-rerun
```

Choose a new output directory outside the repository. Existing outputs are refused, and `python -O` is refused because the original research controls use assertions. The observed local campaign took about nine seconds; this is not a performance claim for a distributed network.

The wrapper performs three explicit adaptations:

1. It stages exact copies of the three frozen source files into the new output directory.
2. It maps the original runner's `PRESERVE` tuple to four fixed, repository-relative artifacts of the prior maximum-flow study. Their hashes are verified before execution and again afterward.
3. It writes a new wrapper receipt and checks that the new run reproduces the original counts and comparison bytes. It does not rewrite the original result, source hashes, observation environment, or timing.

The wrapper is a publication convenience, **not the source used for the archived original execution**. Its own SHA-256 and changed preservation-path context are recorded separately. No algorithm, instance family, assertion or original source byte is changed. If the archived prior-study files differ, the wrapper stops; do not refresh historical expected hashes to force success.

The output includes fresh source copies, a fresh `static_campaign_result.json`, the complete comparison gzip, example readback, and `portable_wrapper_receipt.json`. New output paths, preservation-object paths, environment and timing naturally differ from the original observation. The sequential record digest and deterministic compressed record digest must match.

## What the reference checks

The main campaign compares complete solution sets from a literal 0-1 linear-constraint interpreter, independently enumerated per-domain deliveries, and the failure-eliminated row-subset/domain-union condition. Replicas never count as distinct coding rows. Shared reservation examples and binary-y readback are retained separately from the systematic instance count.

The original result is 68,864 instances, including 355 where every known failure has an offline solution but no common static plan exists. It supplements the proof; enumeration alone is not a universal theorem. The pre-existing maximum-flow research and its evidence retain their separate identities.
