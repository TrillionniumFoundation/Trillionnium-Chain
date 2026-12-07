# Payload accounting for the frozen native performance run

The raw JSONL and unchanged ELF establish the observations below. These are complete synthetic safetensors file payloads, including the 4,104-byte length/header region; the metric does not isolate floating-point tensor bytes. The denominator of goodput is actual complete-transfer wall time. Its numerator is exactly one complete payload file per row.

| Payload bytes in raw row | Unique original chunk geometry | Native successful-return gate | Payload SHA-256 |
|---|---|---|---|
| 8,388,608 | 2 × 4,194,304 B | `report.downloaded_bytes == 8388608` and `completed_fetches == 1` | `feacdb97e6a6da0e2a82b468a30f78ea69803dc6df5f52c1b9e799abb98d9baf` |
| 33,554,432 | 8 × 4,194,304 B | `report.downloaded_bytes == 33554432` and `completed_fetches == 1` | `ead6cd19dfeac0af74eba34e55c9ba5aa18b3f54d37864a25e3a16cb5f85f7ae` |

## Directly logged, runtime-checked and inferred quantities

- Directly logged: logical payload size, payload/manifest identities, actual client/source/proxy wire counts, complete-transfer wall time, native completion status, two-peer supplying count and goodput.
- Executed successful-return predicate: the native report’s downloaded bytes equal the entire payload size. A mismatch returns a failed observation before PASS. Every row creates a new temporary destination SQLite store; it does not reuse a previous destination cache.
- Executed fixture predicate: all original chunk digests are distinct. Both sizes are exact multiples of the fixed 4 MiB original chunk size. Native counters increment once after each complete verified original chunk is inserted, adding that chunk’s original length. These source invariants imply 2 and 8 downloaded chunks for the successful rows.
- Logging limitation: the frozen observer did not serialize the native `downloaded_chunks` or `downloaded_bytes` report fields individually. The values above are supported by executed gates and code invariants, not presented as extra raw JSON fields. No raw row has been edited to add them. Future observer revisions should emit both report fields and the manifest chunk list explicitly.

The two-source transfer does not multiply the client numerator by two. Source preparation independently reads/verifies the full member at each logical source, and that extra source work remains in the actual timing/CPU and cumulative source credits. Source work counters are logical reservations, not physical disk traffic.

## Exact relevant source identities

- `trillionnium/crates/trnm-data-availability/examples/parallel_throughput_observer.rs`: `5e5b78dc07b8b035d4c2a20c34d324f77508cade35ac78dee176cddc9b9be381`
- `trillionnium/crates/trnm-data-availability/examples/parallel_throughput_observer/fixture.rs`: `9c235f2a6d47f078a2aa3e5851948db551a050fb7362962193b7a9b7265976a6`
- `trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer.rs`: `20ef097201cba9ebaf138493d3a2327e7a00db935792fc16ae391b1290de14e6`
- `trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs`: `776eee3d5f62f6d251ef48cd06058d75f6bae81afc05e4cce63da0667acb2be9`

Verified source copies are in `bt-multi-native-v6-src/` under the shared audit scratch directory. The ELF identity and complete 16-file source map are in `performance-elf-manifest.json`. The raw JSONL SHA-256 is `3e57179afabf501026e8ffed98b2a898fe77306f81e4acf4e530aac2418bcb85`.

In this repository checkout the same source paths are directly under `trillionnium/`. The original JSONL is retained losslessly as `attempt07-performance.stdout.jsonl.gz`, with its uncompressed identity in `raw-logs.json`.
