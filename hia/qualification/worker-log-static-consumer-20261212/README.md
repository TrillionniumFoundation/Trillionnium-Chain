# Borrowed Log ABI and shared-owner static archive

This batch adds a real borrowed Event/Progress ABI and a deterministic thin
static archive. The complete HIA encoder and existing append transaction execute
inside the native call; there is no hosted business proxy. The ordinary Worker
consumer integration is a separate qualification.

The 16-word field frame preserves the caller timestamp and never reads the
realtime clock. The thin archive contains only the Log adapter and encoder and
uses the unchanged six-object Ack archive for the single append reader/cache.
All eight native objects and 25 relocations are checked in actual final images.
The old v1 prefix remains exactly 551 bytes.

[Borrowed and allocation observations](borrowed-static-observations.json) retain
16 actual C/C++ executions: four unchanged Ack callers, four mixed legacy Log
callers, four borrowed callers and four owned allocation controls. The unchanged
[original Log comparison](original-log-observations.json) completed all six
tests: 54 complete comparison groups, 116 ordinary requests, 42 private observer
refusals, 35 filesystem pairs, 17 capacity/order pairs and four C/C++ clients
with 28 calls. [Readback](original-log-readback.json) checks all retained complete
file states. Private observer DTO refusals are not counted as borrowed ABI calls.

The [exact source manifest](log-static-source.json) binds 167 inputs and the
87,710-byte thin archive SHA256
4068a69b7fc770774939f4d66da0ec311dfb0728d8c592567c8833e38ebec556.
The 109-input TaskLock and 138-input Ack closures remain unchanged.

These receipts are complete result metadata and source identities. They do not
contain every ELF or filesystem fixture. Full raw observations remain in their
retained evidence directories or verified lossless retention archives.

This does not qualify allocation/panic equivalence, retire any of the original
26 Rust packages, close the nine global retirement gates or activate production.
