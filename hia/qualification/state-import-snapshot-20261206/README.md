# Native SQLite snapshot observations

**Observed result: SCOPED_FUNCTIONAL_AND_HELD_WAL_PASS. Strict snapshot qualification: FAIL.**

The [single-process snapshot implementation](../../platform/state_import_snapshot/README.md) keeps the checked SQLite transaction, metadata and complete private target rows inside one native owner. HIA controls SQL continuation, complete row construction, sealing and publication after the actual final statement cleanup, COMMIT and database CLOSE.

This checkpoint retains fresh canonical ordinary and held-WAL observations, their earlier failures and independent readback. [report.json](report.json) gives the scope, exact copied-record identities and the remaining mandatory controls. The base published head was `c945dc4efd03c496c8cc91d14fc55803efd2658e`; qualification binds the actual candidate file manifests rather than transferring a result to a later Git head.

## Actual canonical executions

| Observation | Final ordinary custody | Held-WAL interleave |
| --- | ---: | ---: |
| Native public invocations | 132 | 15 |
| Actual original Rust invocations | 21 | 5 |
| Corpus controls | 12 | 1 independent interleave |
| Actual observed provider calls | Not counted by this scoped client | 610 |
| Complete rows in the held predecessor / successor | See individual ordinary cases | 6 / 5 |
| Maximum value actually exercised | 16,777,216 bytes | 16,777,216 bytes |
| Source and loaded-artifact ending checks | PASS | PASS |

The final [ordinary v3 report](ordinary-v3-report.json) records 34.697517514 seconds including its fresh original/native build and ordinary run. It compares complete original metadata and every row for empty, ordinary, binary-key and full-value fixtures. It checks independent owners, retained results across owner destruction, strict public framing, a 641-byte request refused before copying, persisted corruptions, symlink refusal before OPEN, immutable retained rows after disk mutation and actual normal/refused cleanup.

The API's 640-byte request limit does not reduce row output. Its admitted maximum complete row response is 16,843,000 bytes. The original 100,000,000-row count bound remains in the implementation; full 100,000,000-row capacity was not executed.

The [held-WAL v2 report](held-wal-v2-report.json) observes the actual successful BEGIN, metadata row, metadata exhaustion and metadata statement FINALIZE before pausing the reader immediately before its row PREPARE. The actual original Rust writer commits a successor while that read is held. The old native owner then returns all six predecessor rows; a new native owner returns all five successor rows. Both explicit closes report a real zero provider-reset count. The worker exits 0, has empty stderr and leaves no owned process group.

The WAL library is a qualification-only link around the exact three production objects and the actual provider. Its wrapper invokes the real provider once with unchanged arguments and preserves its real u64 return. The callback observes and synchronizes the normal interleave. The production library retains only its four public opaque entries; the observer setter exists only in the separately identified qualification library. [The observer build record](held-wal-v2-native-build.json) preserves those object, export and final-image identities.

## Independent readback

[readback.py](readback.py) reads actual retained ordinary wires without loading or executing native code. Its [final result](ordinary-v3-independent-readback.json) verifies all 132 native calls and 21 original invocations, 302 stream-file identities, 48 complete original rows, 51 complete native row replies and 15 metadata replies. It independently recomputes each complete row digest, checks missing-row and oversized-request responses, and rereads all streams at the end.

[readback_wal.py](readback_wal.py) separately reads actual provider request/response pairs, original outputs and native rows. Its [result](held-wal-v2-independent-readback.json) checks 1,260 retained stream files, derives the successful BEGIN/metadata sequence from actual SQLite response codes, verifies same-worker monotonic ordering of pause, writer completion, release and resume, and checks all six predecessor plus five successor rows. The records remain unchanged at the end.

These readers do not execute native code. Ordinary wire readback alone does not independently establish opaque pointer identity or post-destruction memory reads; those checks remain actual assertions in the retained runtime qualifier.

From the repository root, each reader accepts an independently restored complete observation directory:

```sh
python3 -B hia/qualification/state-import-snapshot-20261206/readback.py --qualification /absolute/path/to/ordinary-v3 --output /absolute/path/to/new-ordinary-readback.json
python3 -B hia/qualification/state-import-snapshot-20261206/readback_wal.py --qualification /absolute/path/to/held-wal-v2 --output /absolute/path/to/new-wal-readback.json
```

## Exact implementation and provider binding

The [final native build](ordinary-v3-native-build.json) records a 635,520-byte production library with SHA-256 `3b602677fbe63a8a1a0e9df9b5e7c6321f3fbe63a44f7d5e26ffdab4ad2a998a`. Its business images, mechanical driver and public library were freshly built. The retained native HIA provider was reused only after complete source/native/witness/object verification and actual loaded-artifact checks before and after execution. Its 1,881,920-byte library SHA-256 is `13433e5cb10e21991ae365666f24a7f91ee27f2f9aa77dc2941d22149cadd887`.

[The original reference record](ordinary-v3-original-reference.json) retains the fresh locked, offline original Rust build and the actual standalone reference identities. [The final source freeze](canonical-source-freeze.json) identifies the 26 new module/test files; the detailed build and execution reports also bind their complete imported source and provider graphs.

The coordinator delegates the original checked scan with only its entry declaration renamed. The mechanical carrier does not translate SQLite columns or make row-acceptance decisions. Persisted application `state_root` follows the actual original read-snapshot scope: it is retained rather than recomputed. The corpus separately observes that original export-integrity validation can reject that altered root. No verified-export, finality or production Node authority follows from these observations.

## Preserved attempts and corrections

| Attempt | Actual result | Preserved interpretation |
| --- | --- | --- |
| [Ordinary v1](ordinary-v1-report.json) | FAIL before native business execution | The SQLite `cc1` compiler was terminated by `Killed`; Cargo exited 101. The underlying host cause was not established. Actual stdout/stderr and the source-fence PASS are retained. |
| [Ordinary v2](ordinary-v2-report.json) | SEMANTIC_PASS | Earlier helper/document source identity. Its independent [wire readback](ordinary-v2-independent-readback.json) also passed; this result was not transferred after the helper correction. |
| [Held-WAL v1](held-wal-v1-report.json) | FAIL before observer assembly or worker execution | A non-anchored SQL-length regex also matched identifier suffixes. No native interleave ran. |
| Ordinary v3 | SEMANTIC_PASS | Fresh execution after exact-identifier parsing and clarification of the driver's historical source-only handoff wording. Runtime parameters and budgets were unchanged. |
| Held-WAL v2 | HELD_WAL_PASS | Fresh normal concurrency observation after the corrected helper was captured in the production build. |

[The static SQL check](wal-sql-static-check.json), with its [retained script](verify-wal-sql-literals.py), verifies the corrected four literal widths of 14, 1,338, 598 and 6 bytes, complete function identities and exact equality with earlier actual provider-request bytes. That static observation executes no native business and grants no runtime qualification.

## Remaining mandatory qualification

The records establish the `public-custody` and `held-wal-interleave` scoped controls. The following strict controls remain unexecuted for this final snapshot owner:

- Actual native arena relocation.
- Actual native allocation failure.
- Actual late SQLite failure before publication.
- Guarded carrier lifetimes.
- Negative source and artifact integrity controls.
- The unchanged complete streamed-row qualification gate.

The strict eight-control snapshot gate remains FAIL. Full physical qualification, the complete adapter Clone/write API, application-root recomputation, source finality, persistent Node integration and Rust retirement remain open. The ordinary and WAL reports retain their separate scopes and explicit false full-qualification flags.

The CI partition and complete migration inventory checks passed all 53 tests in 37.892 seconds; [their output](ci-inventory.txt) is retained. The [repository check](repository-check.json) also passed. CI preserves independent ordinary-snapshot and existing full-row-stream output directories with always-run artifact upload, while keeping the existing job budget and full-stream assertions.

## Complete retained archive

The original 23,578,924-byte gzip archive is preserved unchanged in three parts, each at most 8 MiB. Its SHA-256 is `ed2555bcc69c2174bf1de535a949d12e319c416a3dc23a47fc8b5c1aa63794d7`. [The ordered part manifest](archive-parts.json) binds each part and the complete original Git blob identity.

[The complete member manifest](members.json) accounts for 3,088 entries: 706 regular members, 2,380 content-deduplicated hardlinks and 2 actual symlink fixtures. Regular payload is 163,573,885 bytes; logical file bytes including the exact symlink text total 378,327,800. [Independent archive readback](archive-independent-readback.json) streamed every regular payload, resolved hardlinks only to already verified archive payloads, checked exact original link text/type and included target mappings, and verified the complete gzip CRC and identity. No files were extracted and no symlink was followed. [verify_archive.py](verify_archive.py) retains that reader.

Only the successful v2/v3 reproducible Cargo target trees were omitted: 614 files, 188,056,366 bytes, with every original file's hash, size and mode retained in [the omission record](omitted-cargo-targets.json). All actual standalone original executables, native/provider binaries, source snapshots and raw invocation streams remain. The first failed build's complete earlier archive also retains its target. [Delivery notes](delivery-notes.md), [the delivery report](delivery-report.json) and [the exact pack plan](pack-plan.json) preserve the packaging scope and history.

Reassemble to a new absolute path with:

```sh
python3 -B hia/qualification/state-import-snapshot-20261206/reassemble.py --output /tmp/state-import-snapshot-observations.tar.gz
```

The retained [reassembly check](reassembly-check.json) reconstructed and verified the unchanged complete archive. The [immutable upload receipt](immutable-blob-upload-receipt.json) records the three matching Git blob responses; branch publication is a separate operation.
