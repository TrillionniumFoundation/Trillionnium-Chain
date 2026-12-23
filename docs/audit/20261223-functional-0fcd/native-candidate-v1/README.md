# Native candidate v1 original output archive

This directory preserves the first Native candidate run and the two subsequent fixture restoration attempts. Retrieval did not execute Native tests or modify repository files.

## Verified result

| Original stage | Observed result |
| --- | --- |
| Account query module | 15 passed, 0 failed, 0 ignored |
| Four readback/classification selections | 4 passed, 0 failed, 0 ignored |
| Active-state integration selection | 2 passed, 0 failed, 0 ignored |
| Native candidate job `1a2a283a5b0-d253-124f1` | Failed overall; all 21 selected tests passed before Clippy |
| Clippy `--lib --tests -- -D warnings` | Exit 101: missing original `header.bin` and `work.bin` include files |
| First fixture attempt `1a2a2962176-d253-1273c` | Failed: Git could not read the first requested original blob path |
| Fixture restoration `1a2a297cb4f-d253-12763` | Succeeded; original receipt records 15 restored/verified original files |

The original candidate source receipt pins HEAD `8089632b9307882fdade69e20d951bcdcf6d3d15` and six Cargo/Rust inputs, including candidate `store.rs` SHA-256 `c92f8d986ea65f2e193213b8faeb24fd4939d17876e42b09bef2d63a6da45aa6`. This is evidence for the recorded source scope, not a claim about later source changes, successful final Clippy, native HIA feature qualification, throughput, or deployment readiness.

## Integrity and layout

- `native-candidate-v1.tar.gz`: unchanged downloaded compressed archive, 21,352 bytes, SHA-256 `4918aacc9027f6a72cd87965a99e79d52bea4b7d4532f1153c95fe20946984f1`.
- `remote-manifest.json`: all 32 original candidate directory files plus `fixed-original-fixtures.json`, with byte lengths and hashes. All 33 match after extraction.
- `node-epoch-candidate-v1/`: complete original folder, including each stage's stdout, stderr, JSON result, source receipt, and aggregate summary.
- `fixed-original-fixtures.json`: unchanged original restoration receipt.
- `jobs/<job-id>/`: authoritative terminal status and complete durable stdout/stderr for all three original jobs plus the archive-only job `1a2a29bc7b3-d253-127c7`.
- `remote-transfer-receipt.json`: archive source files remained byte-identical across archive creation.
- `transport-capture.json`: original binary transport chunk, version token, complete job reads, and observed statuses.
- `retrieval-receipt.json`: local archive and every original file validation, exact test counts, and retained failed outcomes.
- `verify_retrieval.py`: the extraction/verification procedure that produced the receipt. Outputs are create-only; running again in the same destination intentionally fails rather than overwrite originals.

Remote originals: `/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223/`.
Local retrieval: `/tmp/chain-audit-0fcd639f67e3/native-v1/`.

No archive extraction entry is a symlink, absolute path, or parent-directory traversal. Stored job output is complete and untruncated according to authoritative status and byte-cursor receipts. Exact SHA-256 checks here establish byte identity only.
