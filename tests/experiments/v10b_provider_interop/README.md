# Original provider integration tests on the V10b workspace build

Twenty-three integration test programs from the [full test workspace](../v10b_workspace_cpu/)
reported 190 passes and one ignored public fixture preparer. Execution used the pinned static
OpenSSL 3.5.9 provider. The registry for each test executable was read with
`--list --format terse`. Normal execution used the package directory and
`--test-threads=1`. Binary hashes were checked before and after each invocation.

| Crate | Passed | Default ignored |
|---|---:|---:|
| trnm-pon-node | 130 | 1 |
| trnm-mvcc-fee | 44 | 0 |
| trnm-crypto-primitives | 14 | 0 |
| trnm-data-availability | 2 | 0 |

The first sequential driver completed 19 programs and timed out in
root_witness_provider_v5_native at its own 460 s ceiling. Its incomplete transcript is
preserved. The remaining four programs, including a clean retry of the interrupted one,
ran separately with a 2,400 s driver ceiling. The latter program took about 660 s.
The 460 s attempt has no terminal verdict. It contributes no passing tests.
Each original libtest case, feature set and source input was unchanged.
The final count reconciles 191 names to the original registry, exit and complete terminal
summaries. Two programs interleaved diagnostics between a name and its result.
Counting only same-line outcomes would lose two passes.

The ignored fixture exporter was executed separately from that identical executable.
Its original selector and independent named reader passed. All four public packet
digests and the configuration digest were checked against the new manifest.
This prepares inputs only. The target had not been admitted, no paired consumer
ran here, and the expected case labels are not observed application results.
The records omit the configuration and packet bytes. Provider preparation, native
integration, independent verification and the [seven policy categories](../v10b_pq_contracts/)
remain separate observations.

Run from this directory with sibling v10b_workspace_cpu and v10b_original_cpu available.

```sh
python3 -B test_harnesses.py
python3 -B check_harnesses.py | cmp - summary.json
python3 -B check_harnesses.py --source "$V10B" | cmp - summary.json
```

Source mode matches all 23 test entry files and the provider preparation script,
and independently reads the three native TLS CLI manifests. Compressed transcripts,
original summaries, binary hashes, registers and the partial run are in records.json.
The collector projects this particular driver's recording layout. This measurement
does not attest a production runtime, an independent operator or whole-chain readiness.
