# Independent development lock correspondence

The actual Cargo resolver execution produced commit
33e8a7256f54328c8bb764d3fa09f75bf52fa3a9, tree
7fda444731acb216d71e1e765083dc3a3655cb67, with parent
3950844bab5c0347de0d456c03476f895a7c266f. Only tests/fuzz/Cargo.lock changed.
The source commit is retained as a merge parent, preserving its execution identity.

Cargo 1.95.0 generated the updated lock. The native lock contains 188 package
entries and the independent development lock 155; these are lock denominators,
not platform-filtered metadata node counts. Every shared package version agrees.
Both new locked/offline metadata commands succeeded from the committed source.
The native lock bytes remain unchanged. No fuzz target ran, and this task ran
zero native tests.

The original retained archive contains 247 files from preparation 02, offline
resolver 03, online resolver/failed commit 04, and successful commit/metadata 05.
Their original failures remain failed. The separate first launch failed with
exit 127 before its requested interpreter could execute; its durable runtime
receipt is preserved in runtime-originals.json. Phase 04's resolver had succeeded,
but its commit failed because this private checkout had not retained the actual
source checkout's partial-clone metadata. Phase 05 copied those three observed
configuration values while keeping implicit Git lazy fetching disabled, then
performed the normal commit and fresh metadata commands.

With Python's standard library, verify all retained bytes without executing
source, Cargo, or the network:

    python3 -I -B verify_original_evidence_v2.py original-evidence.tar.xz original-export-result.json

This reader checks preserved evidence and actual source bindings. It does not
attest independently to a remote machine. It does not establish cryptographic
qualification, a complete test-suite result, or current-branch CI success.
The earlier current-branch CPQ1 and dependency-policy failures remain recorded;
a new CI run against the published successor is required to establish its result.

## Original reader-bound failure retained

The first publication preparation failed because its new portable reader used an
unreviewed 4 MiB per-member bound. Two retained original source-path listings are
4,518,146 bytes each. The v1 reader and original failed job are retained. The v2
reader uses the manifest-verified exact 4,518,146-byte maximum and 11,208,829-byte
total, while checking every original member name, length and SHA-256. No original
execution evidence, source file, qualification value or CI outcome was rewritten.
