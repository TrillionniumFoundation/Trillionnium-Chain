# Chain Ack f0 owned-buffer cross-target observation (2026-12-24)

This observation uses the exact tracked Chain Ack decision kernel hia/src/worker_agent/ack_flush_verdict.hepta at context commit 4e6de45cde63be5df266388683c2470d046eb5bd (blob b18a1ad02da4fb78769d5f9321215f06fbd85218). The original Rust test's closed source recovery extracted the exact retained Ack classifier value core (SHA-256 6176b1ff01a4997624a83a7219bcd8f32472e8f57278f071450905b057b14264), built its existing observer with pinned Rust 1.95.0, and actually executed all 256 original valid cases. The original test's 1,545 malformed/capacity cases supply atomic-refusal expectations.

Unmodified pinned upstream Hepta f33d8da316de8fdf27b504371f1a5310997ff548 correctly refuses direct LLVM emission of the original f0-only program on both architectures: E_HIA_PROGRAM_LLVM: native profile requires between 1 and 128 scalar entrypoints. Its external ABI is scalar-only; accepting arbitrary externally forged resource descriptors would weaken this boundary. That intentional refusal is retained.

A separate qualification-only HIA adapter appends three helper functions to the exact component source. The independently checked composed Core contains a byte-identical original f0 function definition. Its scalar xf_observe allocates separate HIA-owned input/output/scratch buffers, initializes them, borrows legitimate descriptors, calls the original f0, closes loans, reads actual status and buffer chunks, and drops all owners. Only xf_observe is exported. This is not an alternate production backend or a fix that relaxes the external byte ABI. The C driver uses the unchanged reviewed finite multi-slot allocator primitives and exact calloc adapter, observes returned words and counters, and contains no Ack decision implementation.

| Observation | Each target |
| --- | ---: |
| Exact original Rust-valid cases | 256 |
| Exact original malformed/refusal cases | 1,545 |
| Cases total | 1,801 |
| Actual internal f0 calls (9 fresh owned-buffer observations per case) | 16,209 |
| Actual compared output words (status, every input/output/scratch byte incl. zero-padded tails, adapter guard and counters) | 16,218 |
| Successful allocations/releases | 48,609 / 48,609 |
| Outstanding / denied / peak | 0 / 0 / 3 |

The x86-64 ELF ran directly on Linux; the AArch64 ELF ran under the exact reviewed QEMU 8.2.2 executable. Both exited zero with no stderr. The complete actual outputs are identical to the expected 129,744 bytes, SHA-256 0632947ca5e6c205757741f637b4dad2f7b913fa8c43687814cac4e03bd0add4. This includes four additional invalid adapter guard cases that do **not** invoke f0.

[observation.json](observation.json) binds the exact source, original Rust observer, Core/function equality, tool identities, artifact and byte-stream hashes. The archive contains original and composed HIA, adapter, exact generated C driver, corpus, generated original Rust oracle source, input and raw output, raw execution reports, both target objects/ELFs, and both actual/expected byte streams. Every archived member was reread and checked. Compiler receipts and original Rust binary embed private paths, so those original bytes are not included; their exact digests are retained. No private local path is included in the archived file bytes.

**Scope limit:** actual original f0 body semantics and atomic input/output/scratch behavior are observed through internally valid HIA-owned descriptors, not the external borrowed-byte C ABI. This does not qualify the stock foreign resource ABI, physical AArch64 host, Node/Worker I/O or normalization, or any production route. The reviewed scalar ABI boundary remains unchanged; external byte ABI requires separate reviewed target-specific ownership/admission and exact artifact qualification. No chain source, stock compiler pin, production switch or migration gate was changed. Whole-chain cross-target remains OPEN.
