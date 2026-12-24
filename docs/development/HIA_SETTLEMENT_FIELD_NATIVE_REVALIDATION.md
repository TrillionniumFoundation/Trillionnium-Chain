# Settlement native field candidate: complete gate and retained recovery evidence

## Scope

This development report separates observed native-stage results, incomplete full qualification, and source recovery. It does not qualify W1's separate four-second service budget, the complete chain, constant-time behavior, node integration, or activation.

The original cloud execution workspace became unavailable with an exec-server HTTP 502. The results below were read before that outage and retain that original host identity. Reconstructing identical source bytes on a replacement host is not a new execution.

## Fresh ROG execution on the current lock graph

The complete original SettlementEngine qualifier now passes on the independently checked-out candidate at `23c92dd4f7d7d393ffe77760c2d024ff4341350a` plus the five frozen files listed below. The separate full-evidence reader also passes. This is a fresh execution on host `qian-qi-ROG-Flow-Z13-GZ302EA-GZ302EA`; prior observations were not reused. The compiler remains pinned to SHA256 `87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.

| Current observation | Actual result |
| --- | --- |
| Full original qualifier | PASS, 227.597350271 seconds inside the unchanged 1,200-second gate |
| Native stage | PASS, 80.548717610 seconds inside the unchanged 240-second gate |
| Corpus | 320 fixtures, 2,636 operations, 16,066 native calls, 1,754 height calls |
| Original Rust | 137 registered tests: 136 outer passes plus the retained parent-invoked child, both nested process-death phases, and 2 compile-fail doctests |
| Original static checks | Strict Clippy and formatting passed |
| Fresh original generation | PASS, 47.842040415 seconds inside the unchanged 120-second gate |
| Allocator controls | 162 controls, including 136 allocation failures; 2,058 calls and 1,922 frees; zero bad frees, live blocks or live bytes |
| Integrity controls | 68 passed, zero failed, zero not run |
| Independent full-evidence reader | PASS, 13.767585845 seconds of assessed reader time; separate command wall time 13.829189796 seconds |
| Final source and repository fence | PASS; the five candidate edits remained recorded as edits, not a clean committed checkout |

The full report is 382,904 bytes, SHA256 `4bff6d0e2576f3265361e9e46f8e1448136fd6fd0386293cb4d619c1354666b7`. The independent reader report is 383,032 bytes, SHA256 `239d341a8cb2bdc4561834b86f750733f7a3426caa1bcb7db18d39fec41cf91c`. Its recorded qualification-report identity matches that full report exactly. The native process receipt is 9,850 bytes, SHA256 `d6061e301c649feecbe43638c43555227787450285c17bd3e309738f55bfa5e5`, and records normal completion without timeout and a reaped collector domain.

The original ROG attempt at `f6b4c608375e13772ae22544fa849e22aaf1cf61` remains FAIL. Its original tests, nested phases, Clippy and formatting passed, then the reference adapter lock's exact package-set comparison refused the obsolete Dalek entry. Commit `5a51d791cfdbc734de735dac66fc8992dea2c43b` aligns that reference lock with the current Dalek 5.1 graph and updates its exact digest. The successful run used a new source worktree and a fresh full qualification directory after that fix.

The separately attempted ROG crypto-adapter build at f6 also remains FAIL. Its new dependency metadata contains the literal Rust 1.100 compiler identity, while the workspace compiled with Rust 1.95. The same rustup shim was then observed selecting 1.95 in the repository and 1.100 in the registry directory. Invoking an absolute Cargo executable alone had not fixed the compiler used in each crate's working directory. The unchanged original Settlement runner explicitly pins its Rust compiler and completed successfully. No failed crypto target was cleaned or relabeled; integration owns the fresh 17-method revalidation of the restored test file.

### Fresh M05 coupling checks

The recovered M05 composition was rebuilt and checked on ROG before the Settlement lock fix. The public builder, independent build reader, nine integrity groups (379 controls, ten actual CLI invocations, zero skips), and actual smoke, boundaries, capacity and cross runtime groups all passed. The separate native-evidence reader passed, covering 122 methods, 11 histories, 58 validations, 24 cross methods and one cross history. These are fresh ROG results; they do not reuse the original host's ptrace-denied smoke attempt.

The independent M05 evidence report is 237,821 bytes, SHA256 `e11d8e0b35002214aaec4f295ce219134a06bb78e515a23b0a06b321d1242688`. Its source-set SHA256 is `6f26721b1054f4420a1bfa557f2dcacbc8c32046c98270d5c4d68b01f800bfcb`. Unrelated current-lock fixes did not require repeating these completed native groups.

### Retained current reports

All complete original, generator, native, allocator and integrity raw evidence remains at:

`/home/qian-qi/work/chain-hia-recovery-64f3701d1f86/settlement-rog-validation-v2/settlement-full`

The independent result remains in the adjacent `settlement-independent-reader` directory. The v1 failure directory and source tree remain intact.

A 38-member development archive retains complete selected reports, receipts, the source-bound session, M05 evidence and both failed-attempt diagnostics. All member identities were verified after transfer. The XZ archive is 260,112 bytes, SHA256 `3ffa45dd66ab0630f223b8fd933c9c33df3d96b6af2b34b2146e9e2b168381a1`; its decompressed TAR is 4,208,640 bytes, SHA256 `5109169629e11e1aee515725a32e5ef372b324fa75d3a71fbf42afff97a34a0d`. It preserves the exact members of the original gzip summary archive, SHA256 `9c2f33c8cf6bb40917f289340d05475e0c5407116502ced05daf8c52058713b5`.

This selected-report archive is explicitly not a complete qualification archive and cannot replace the original directory as input to the independent full-evidence reader. The large raw streams remain in that complete original directory. All reports continue to mark the separate four-second service budget, store qualification, node integration, whole-chain completion, cross-target qualification and production activation false.

## Actual prior failure and implementation

GitHub runs 47074255858 and 47074223897, both at 987491fc3ed2258870c475a26c7bde3115bff68b, reached the unchanged 240-second Settlement native limit before completing the fixture corpus. The first stopped after 302 fixtures and 2,445 operations at 240.107371453 seconds; engine_apply and engine_new accounted for 198.028932 and 26.983203 seconds of retained calls. No value mismatch was observed before timeout.

The candidate changes only ed_init and the already guarded canonical path in ed_fe_mul. Initialization reuses 88 identical pure scalar constants without reordering writes. Field multiplication still checks complete spans and accumulator disjointness, reads each guard word's eight bytes in order, and rejects any nonzero high byte. Its two-term loop preserves read and accumulation order. Full-width ed_load64 and ed_store64 remain unchanged. The generic multiplication fallback remains byte-identical, SHA256 57baac5862f3c27402d01059f3dec4e8866fcc3e014f1f2d8e2aa05283f5508a.

A proposed branchy word-transfer optimization was measured, found slower, and reverted. Its failed measurements were retained. Independent review found no new alias, bounds, overflow or partial-trap difference in the retained candidate. The receipt unit remains at 8,182 operations within its existing 8,192-operation limit.

## Prior observed validation

- All 17 crypto test methods passed in 49.815 seconds with zero skips, including the actual original Rust adapter using locked curve25519-dalek 5.1.0.
- The field comparator executed 210 cases / 420 calls. Frozen/current word and initialization helpers executed 1,524 calls across direct and selfhost backends, retaining full backing-byte hashes, guards, outputs and partial writes after traps.
- The complete standalone Settlement native stage passed in 218.525278143 seconds under the original 240-second limit: 320 fixtures, 2,636 operations, 16,066 native calls, 169 fee calls, 1,754 height calls, and zero live owners.
- A separate observation-core reader replayed all 23,140 records without executing the engine. It explicitly retained whole_gate_qualified=false.
- Allocator observer construction and the unchanged allocator stage passed in 2.896659063 and 6.045754947 seconds.

The complete 1,200-second qualifier was attempted from an isolated e28f0858ff383d86ac6056cf0bea7a8318ccffb1 worktree with a fresh Cargo target. Its actual result was FAIL after 40.461343543 seconds, before the native stage: 135 ordinary original tests passed, one existing parent-invoked child fixture remained ignored, and both compile-fail doctests passed. The original native_openers_refuse_nonregular_sidecars_before_creating_database test failed because UnixListener::bind returned EPERM. That test was not removed or bypassed.

## M05 exact coupling

The original staged preflight correctly rejected stale settings:ed_init. All 27 runtime images and the emitter were then recompiled under the original 30-second stage / three-second cleanup limits. Only Settings and Ed images changed. The unchanged HIA emitter produced the prefix from their actual lengths.

The unchanged public builder rebuilt all images afresh and passed. Its separate --verify reader passed. All nine build-integrity groups passed: 379 controls, ten actual CLI invocations, zero skips/errors/failures. The original --staged preflight then passed.

The actual M05 smoke qualifier failed before its first native frame because strace PTRACE_TRACEME returned EPERM. It completed zero runtime controls. Build admission is not represented as a successful runtime qualification.

## Byte identities and recovery

| File | Recovered SHA256 | Relation to prior execution |
| --- | --- | --- |
| hia/src/crypto/ed25519_group.hepta | a7f58ca30c70c0099e2f7db45a05f250bfbf80b5f2742ed6a64c75f04468dcd3 | Exact, 101344 bytes |
| hia/tests/test_ed25519_word_io.py | 1d309b4f7e6f98f70555d1db21f6000f642208a38925e1cc147c48fb1f3295c3 | Exact, 13382 bytes |
| hia/tests/oracles/ed25519_word_io_original.json | ca318495a2726dfef8db87a6c270cba6c4bd7a689ac7d5d747c05b6b9788e65b | Exact, 29534 bytes |
| hia/platform/mempool_node/composition.json | 66cffc2c68f4e68cae956038704407dccaccc7c60fb0731e36cef3d7e89abdfc | Exact previously built plan, 540221 bytes |
| hia/tests/test_ed25519_field_words.py | 1b143087cc18245a042c7bfaa41d4a7a57775403f36f9f18554e68119aa9c102 | Recreated test candidate; fresh validation required |

The prior field-test text was 23287 bytes, SHA256 1dc1064cbaaee603f676705e3e1841aab7c8fc5b394b6b8f83566783cc38f1ac. Its complete formatting was not retained off-host. Recovery expands the same two value sets to cover all high bytes and preserves the original negative cases, but does not claim byte identity or reuse that test file's prior validation.

The prior complete Settlement image was 2059024 bytes, SHA256 5835452f105748c91e9b30d2006cf7834941b42e325fc3c1aeedba45bdb08dad. The prior complete M05 image was 9428075 bytes, SHA256 209eeed11f4b78560a73ee24099483723b33927eee8eb69a6830508ebfc85ea5.

## Retained prior report identities

| Record | SHA256 |
| --- | --- |
| ed25519-final-full-controls.log | 0d0f67d20d25905bef807d21fc1d103e8c40137f3448fd619a65d0dce5dd1fba |
| settlement-unroll-native-stage.log | eea4364d0d3cc9a4c0bcae68d08ea9881f04d2f08444d284df1fb625f50177eb |
| settlement-unroll-observation-core-readback.json | 1fef4c9865b2a4b3e7d5afdcf492e429ef64b381e2dceb0f30799394cc2397ed |
| settlement-full-qualification/report.json (FAIL) | c34a2a7ae4e10d75c8f272bfbc8277edb5eb18c4838e68e23abe458fc6c0b49d |
| settlement-m05-canonical-build/build/build.json | d528997355af10d7ab8d656366f2eef63cc568ed600e8c2adcaad2fb55199943 |
| settlement-m05-build-independent-readback.json | 476f3cee08047d398a037f63dfcbac5249f74f0902d66b9f362a5cbfc09d0640 |
| settlement-m05-integrity.json | f8db214238adb88ec1d9dade955da4e11614fc6ce4c6e4a2c555b82aedec23c6 |

The fresh replacement-host execution above retains its own source fence, compiler records, original tests, complete native stage and independent reader results. Prior failed observations remain failures.
