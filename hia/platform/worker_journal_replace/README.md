# Concrete MessageIngressRecord snapshot replacement

This owner implements the active `worker_journal::replace<MessageIngressRecord>` transaction: encode all replacement records, acquire the snapshot lock, read and validate the current raw journal, compare its SHA-256 digest, and invoke the atomic writer only when the digest matches. The original Rust operations and declarations remain in the repository. This module does not activate a replacement worker or retire a Rust crate.

## Business code and platform boundary

The complete 22-field encoder is [journal_ingress_encode.hepta](../../src/worker_agent/journal_ingress_encode.hepta). The snapshot hash and digest comparison are [journal_snapshot_digest.hepta](../../src/worker_agent/journal_snapshot_digest.hepta). Both are genuine HIA function bodies compiled through the pinned self-hosted direct machine-code backend. The resulting objects are linked directly; there is no runtime Rust serializer, host hash callback, or journal proxy.

`adapter_linux_x64.S` describes the remaining ABI and OS-owner call sequencing. The actual HIA constructor `emitter.hepta` emits that reviewed machine object together with the exact admitted reader and snapshot-lock image bytes. This is an explicit remaining assembly boundary: the transaction owner is not represented as a wholly genuine HIA control-flow implementation. Build-time Python, GNU assembler, linker, and object tools remain declared construction inputs.

The constructor consumes `WJRPIMG1`, the first 8,192 bytes of the admitted lock image, and the complete 53,248-byte reader image. The linked writer supplies the lock image's identical file-owner tail. The reader has an independent exact file-owner image. Build checks require every embedded byte and relative placement to match. A verified private symbol rename changes only names for the encoder, digest, and writer entry; instruction bytes, constants, symbol offsets, and relocations remain identical.

The ELF products require the declared Linux x86-64 libc boundary, eager binding, GNU RELRO, a writable non-executable stack, and no writable-executable load segment. Ordinary use of these trusted products does not qualify the separate historical dynamic-loader, allocator/unwind, or fault-injection gates.

## Public call

The public declaration is [worker_journal_replace.h](worker_journal_replace.h); the machine-readable contract is [abi.json](abi.json).

```c
uint64_t trnm_worker_journal_replace_v1(
    const unsigned char *path, uint64_t path_length,
    const unsigned char *typed_wire, uint64_t typed_wire_length,
    const unsigned char expected_digest[32], unsigned char result[80]);
```

All spans are valid, live, disjoint caller-owned allocations for the synchronous call. Nonempty inputs are non-null, and explicit lengths are at most `INT64_MAX`. The path contains raw Unix bytes. The typed input uses the private `WJINGE01` representation described in [journal_ingress_encode.md](../../src/worker_agent/journal_ingress_encode.md), including every option and all five provenance fields. The digest is the expected 32-byte SHA-256 of the complete current raw journal, including line endings and blank lines.

The owner measures and validates all replacement records before allocating the encoded output or performing filesystem operations. Valid encoding accepts up to 100,000 records and up to 64 MiB of exact JSONL output. It then acquires the original snapshot lock, reads the current file through the admitted reader, and computes its digest in HIA. A stale digest returns the original semantic stale-snapshot category and leaves the journal inode and contents unchanged. A matching digest calls the qualified atomic writer with the complete encoded JSONL.

The current journal is checked for the original raw-file, final-LF, UTF-8, byte-capacity, and nonblank-record-capacity requirements. It is deliberately not decoded as JSON: the original `replace` operation hashes `read_raw` bytes, so a framed UTF-8 line that is not valid JSON can still be replaced. Byte capacity, UTF-8, and framing refusals precede the digest comparison. Encoding capacity failures precede creation of the snapshot-lock parent directory.

The result is ten little-endian 64-bit words. Words 0–5 contain the magic, encoded byte count, current raw byte count, UTF-8 valid prefix, UTF-8 error length or zero, and reached stage. The final 32 bytes contain the actual current digest once stage 4 finishes. Stage numbers are 1 encoding, 2 snapshot lock, 3 raw read, 4 digest comparison, 5 atomic write, and 6 completed. These diagnostics describe the reached operation; they do not replace the returned status.

Success returns zero. Existing reader, lock, and writer statuses are propagated. Semantic category 3 with low word 15 means stale snapshot; low words 8 and 10 mean byte and record capacity. ABI category 4 with low word 1 means an invalid private typed wire. Invalid raw ABI pointers or extents are outside the owned-span contract. Allocations and cleanup are owned by the composition; destructor-style cleanup preserves the primary result as the original operation does. An error after the writer has renamed the new file does not roll back that rename.

## Normal-process transport

`owner.elf` accepts repeated frames on standard input. Each request is four little-endian 64-bit words `(1, path_length, wire_length, 0)`, followed by the path, typed wire, and 32-byte expected digest. Each complete response is 96 bytes: normal magic `0x00314e504c524a57`, returned status, and the 80-byte diagnostic. EOF between frames exits successfully. Partial framing, unsupported headers, or extra command-line arguments exit with status 64. The transport only moves owned bytes; it performs no business serialization or digest computation.

## Original comparator and qualification

`original.py` extracts 15 declarations unchanged from the pinned original journal and worker main sources: the concrete record and provenance declarations, both capacity constants, and the parent/file/lock/read/encode/replace/write operations. The comparator compiles with Rust 1.95, offline Cargo, `--locked`, release mode, and denied warnings. It preserves the pinned dependency versions and the original workspace's unified SHA-256 feature profile, including `sha2`'s `asm` feature. The precise original whole-workspace metadata identity is recorded in the source and evidence. The standalone comparator is not a claim that the entire original workspace was re-tested.

The retained v2 transaction run executed five tests: 48 original/native functional pairs, a three-request persistent stream in each process, six framing/argument pairs, and four ordinary C11/C++17 consumer processes making 20 calls. Cases exercise every concrete field, full unsigned 128-bit timestamps, Unicode and escaping, raw Unix paths, stale-snapshot preservation, error precedence, 100,000 current and replacement records, exact 64 MiB current and encoded data, and corresponding capacity refusals. Filesystem states, modes, inode replacement, responses, original/native artifacts, raw inputs, build receipts, and source identities are retained.

The digest's independent tests cover 534 observations, including actual 64 MiB match and mismatch calls. The encoder's independent tests cover 974 observations using both Direct and Selfhost products. The composed encoder and digest object hashes equal those independently executed products. Early fixture/manifest admission failures remain retained alongside subsequent passing runs. Adding documentation and its explicit capture entry requires a fresh source-bound qualification receipt; earlier receipts are never relabelled as covering later bytes.

Run from the repository root with the admitted pinned toolchain and compiler environment:

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest hia.tests.test_worker_journal_snapshot_digest hia.tests.test_worker_journal_replace -v
```

This scope closes the concrete replacement transaction under the tested Linux owner contract. Generic `replace<T>` for arbitrary types, complete typed journal reads, full worker activation, allocator/unwind parity, independent loader qualification, and all original Rust retirement gates remain separate work.
