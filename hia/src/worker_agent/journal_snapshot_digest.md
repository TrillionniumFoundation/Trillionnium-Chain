# HIA snapshot SHA-256 and comparison

`journal_snapshot_digest.hepta` computes SHA-256 over the complete raw journal and compares all 32 digest bytes with a supplied expected value. It calls the genuine HIA `tr_sha_init`, `tr_sha_update_full`, and `tr_sha_final_full` implementations from `crypto/sha256_stream.hepta`. It does not call a host hash function or emit a precomputed digest.

## Owned-buffer contract

`f0(raw: readbuf, result: mutbuf, work: mutbuf) -> u32` uses valid, live, disjoint spans. `result` has at least 64 bytes and `work` has at least 1,208 bytes. The first 32 result bytes contain the caller's expected digest and remain unchanged. The next 32 receive the computed digest. Bytes beyond offset 64 in the result and beyond offset 1,208 in the workspace remain unchanged. The input is never modified.

The admitted raw-byte extent is 0 through 67,108,864 inclusive, matching the concrete journal reader's capacity. This kernel itself performs no file, UTF-8, framing, or JSON validation. Its caller must establish the required raw-journal admission first. Hashing includes all bytes, including whitespace and line endings.

The return is 0 for a match and 1 for a mismatch. Return 100 rejects a short result or workspace; return 101 rejects an input larger than 64 MiB. These two admission failures preserve both writable buffers. Workspace admission precedes the extent check. The comparison combines all 32 XOR results without a digest-byte early return; this source-level fact is not a general timing side-channel certification.

## Construction and evidence

The pinned self-hosted compiler produces the actual relocatable object with SHA-256 `ffbc126f5f4bf8e52b05ea4d7226bca0204055716d6d45f64254939fbdcad9c8`. The object used by the replacement composition is identical to the object underlying the independently executed digest test library. No fallback or Python machine-code emitter is used for this business kernel. The authoring generator creates HIA source; it does not execute hashing at runtime.

The retained independent qualification executes three tests and 534 observations: 468 digest/comparison cases, 62 admission refusals, and four large calls. It includes real 2,098,177-byte and 64 MiB inputs, a 64 MiB digest mismatch, and a 64 MiB + 1 atomic refusal. The reference is Python's standard SHA-256 for the independent kernel test and the pinned original Rust `sha2` operation for the complete replacement transaction. Raw inputs, native result buffers, artifact identities, command receipts, and unchanged-source maps are retained.

The first independent attempt correctly refused an invalid component-registry shape before running tests. The corrected registry entry lives within `components.json`'s `includes` map and imports only the required SHA helper functions. That failure remains separate from the passing run.

The kernel does not establish a complete worker, general allocator/unwind equivalence, or Rust retirement. Its precise caller composition is documented in [worker_journal_replace](../../platform/worker_journal_replace/README.md).
