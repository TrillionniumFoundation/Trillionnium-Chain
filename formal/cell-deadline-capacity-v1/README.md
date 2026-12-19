# Complete-version deadline capacity reference

This standard-library reference analyzes a conditional whole-shard service model.
Its theorem and limits are in [the specification](../../docs/development/specs/pon/CELL_DEADLINE_CAPACITY_V1.md).
It imports no production component and opens no network or model. It neither
authenticates placement inputs nor measures domain capacity.

Run the frozen three-algorithm campaign from the repository root:

```sh
python3 -B formal/cell-deadline-capacity-v1/run_campaign.py --output /tmp/cell-deadline-capacity-observation
```

The output directory must not already exist. The run compares integral flow,
exhaustive assignment and cut enumeration on 64,018 fixed cases, checks eight
invalid inputs, and records source hashes before and after execution. All actual
case results are retained in a deterministic gzip stream. The expected uncompressed
case-stream SHA-256 is
`b292843a2c71ab9c789cc2043c66fa9e67fc1f9adc20bb7496eb08cd06d24875`.
Elapsed time and host metadata are observations, not performance thresholds.

`independent_theorem_check.py` separately compares the original cut and a
domain-subset cut, with an independent flow implementation and direct assignment
enumeration. Copy it to an empty temporary directory before running it there;
it writes `finite_check_result.json` beside itself. Its original bytes and hash
are preserved despite the publication filename change.

Failures in the model are known before the service window and each failure set
may select a different offline assignment. The specification gives a concrete
counterexample to an unknown-failure online interpretation. Real packet timing,
unequal indivisible shards, shared bandwidth, codeword consistency, full dependency
closure, current authority, decoding and FinalUse need their own validation.

Frozen local results are in
[the observation directory](../../evidence/cell-deadline-capacity-audit-20261217/README.md).
