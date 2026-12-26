# Rust consolidation current-source review (2026-12-26 UTC)

**HOLD / NO-GO.** This is finite new-current-source readmission for the existing
19-use hash inventory and 21-path lifetime correspondence model. It follows
the prior manual review method in HASH_USE_CONTRACT_V1.md. It is not a
historical evidence rewrite, theorem, deployed-security evaluation, production
qualification or proof of complete source-semantic refinement.

The old maps exactly match all 31+21 declared prior source rows at main
`660e56ddb933c9a30740599d86ea932d07dc6f5e`. The reviewed source checkpoint
`fbd312511e40a0c3e647ef62260a0c2ba3a2b67b` and its descendant `4f69c26958fc0a35ff6f18275a5fe69f6177a6a1` (exact tree `3e7ba15dd6a4033c43503422a24cc890332f0c80`, two additional commits with five PFT/MVCC paths and zero overlap with review/claim-guard inputs) change 5/31 hash-use inputs
and 6/21 lifetime inputs, eight distinct paths. The original review revision,
19-use semantic SHA-256, 31-path and 21-path sets, frozen V1 arithmetic, frozen
V1 source lock and all negative qualification fields remain untouched. The
original pinned source metadata is preserved at immutable base main. Current
map commitments are manually replaced only after reviewing the actual deltas;
the readers and all original adversarial tests are otherwise unchanged.

## Changed source paths and bounded observations
- `trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs`: Full-limb noise path preassembles exactly 66 bytes, original SHA256 domain/length prefixes, label and little-endian counter. Same N*R=R*N=512, four labels 0..3, prior 128-counter rejection bound and progress callback per full digest. Reference path retained. New noise_frame.rs separately read; it has explicit original-hash, differential and cancellation controls. This is a finite source review, not cryptographic proof.
- `trillionnium/crates/trnm-data-availability/src/cell.rs`: Additive public reexports for scoped BEP52 transport/content, sealed Linux content, parallel/windowed source reads and opt-in selected-guard quantized cache. The prior module exports remain; none of the 19 reviewed hash purposes are deleted or redefined. New capabilities are not included in complete callgraph coverage.
- `trillionnium/crates/trnm-data-availability/src/cell/version_content.rs`: Public chunk API retains legacy and independent strong SHA512 checks. Internal CheckedStorageBytes retains private immutable binding/index/bytes, constructed only after original verify_storage_chunk_until under same deadline, then rebinds original full manifest and independently checks strong chunk. New optional validator receives actual checked bytes, can reject only, no digest input. Controlled sealed checks keep original scopes and deadlines. Extra routes are not proven complete.
- `trillionnium/crates/trnm-pon-node/src/ingress/public_v3.rs`: Borrowed cookie and response wire views exhaustively bind original field order, clear only original signature/MAC fields, preserve existing v3 and PQ-v4 domains and SHA384 digest. Cookie server-message and response signing have independent former-clone oracle tests. Queue generation only suppresses repeated known-full try_send; actual enqueue remains try_send, worker dequeue publishes before original native work, exit/saturation disables hints, deadlines/cancellation/permits remain. No new PQ authority; additional race/runtime tests remain necessary.
- `trillionnium/crates/trnm-pon-node/src/pq_rollback_witness.rs`: Opt-in DevelopmentOperation only projects fixed local phase/result enums; disabled default. Existing PWR1/PWS1 framed challenge, request/reply domain signatures, witness id/checkpoint/antirollback and CAS matching checks persist; failure before exchange does not latch, error after exchange fails closed. Read new development_observation.rs bounded outputs/one write, no raw key/state emission. This does not establish production rollback resistance.
- `trillionnium/crates/trnm-pon-node/src/store.rs`: Adds optional bounded legacy historical arithmetic cache and observation timing around SQL begin/readback/completion/commit. Still recomputes root and receipts, persisted actual state readback; transaction errors and native completion remain fail closed and no post-commit cancellation. No source-correspondence claim about newly added full dependencies.
- `trillionnium/crates/trnm-data-availability/src/cell/store.rs`: Original file is an unchanged prefix. New explicit pack_file_batched_16k_until reads stable extent, requires EOF check, hashes every 16KiB chunk and full ordered content, calls original batch and original manifest publication gates. Partial cache commits on error explicitly remain possible. No new whole-file atomicity or authority claim.
- `trillionnium/crates/trnm-pon-node/src/lib.rs`: Additive PFT research modules, process CPU ceiling and NativeCellTaskComputationObservationV1 reexport; no old owner removal. New research entry points do not gain proof/settlement/consensus authority from this review.

## Actual original controls on these source bytes

Before: hash-use 33 tests, 1 failure and 1 error; current-lifetime 25 tests,
5 errors; claim guard 57 tests, 10 errors. Each reports a reviewed source
mismatch, beginning at pon_work.rs. Both original CLIs refuse.

After: same 33 + 25 + 57 = 115 tests passed, no skips, no test modification.
Both original CLIs exit 0 with HOLD/HOLD_NO_GO and unchanged no-production
qualification. Original before and after log digests and all 52 source rows
are retained in the accompanying source-review JSON. These local Python runs
do not assert hosted CI acceptance, native protocol regression, the historical
cross-branch corpus, actual security, or the whole external evidence lane.

The historical cross-branch corpus and public evidence projections were not
modified. Hosted source-corpus identity mismatches and external evidence
verification remain independent blockers.
