# Ingress Snapshot v3 callable foundation on Linux AArch64

This platform implements the twelve existing Ingress Snapshot v3 callable entries declared in `../worker_journal_ingress_snapshot_v3/worker_journal_ingress_snapshot_v3.h`. The public structures, status ordering, borrowed views, owned UTF-8 and JSON error factories, and release operations retain that interface. It is a callable composition; ordinary stdin/stdout transport and Cargo/whole Worker selection require separate integration.

## Composition

The reader constructor accepts `WJRIM003` followed by the complete 33,712-byte original validator. It emits a 61,440-byte reader image with 57,344 RX bytes and 4,096 RW bytes. The original callable File image remains embedded at offset 49,152. The owner constructor accepts `WJISIMG3` followed by that complete reader image and emits the 68,952-byte relocatable owner. Both constructors validate the full request and output capacity before their first write. Their HIA source is generated from complete reviewed platform bytes; literal platform ISA is not counted as rewritten business HIA.

Five separate original HIA programs implement line planning, Ack decoding, Ingress decoding, snapshot digesting, and capture. Their verified Core, all internal functions, other public wrappers, symbols, and relocation targets remain unchanged. `borrowed_operations.py` reuses the published explicit actual-slice entry implementation under its existing `trnm.worker-decisions.aarch64-rust-slice-extent.v1` profile. This reuse does not import the Decisions qualification claim. Every build retains and independently re-emits the original one-MiB bounded reference.

Each operation receives six AAPCS64 words: input pointer/length, output pointer/length, and scratch pointer/length. Lengths must fit `isize::MAX`; nonempty null ranges, unsigned address wrap, and overlapping ranges involving a mutable loan are refused before entering Core or touching caller memory. Empty ranges do not access their pointer. The four entry refusal values are exactly `0x80000001` through `0x80000004`; original Core results retain the complete `u32` range. In particular, a set high bit alone is not an entry refusal. Original 64 MiB raw-history and 100,000-record business limits remain unchanged.

## Emission and native linking

Use a fresh output directory and the repository's fixed compiler checkout:

```sh
python3 -B -m hia.platform.worker_journal_ingress_snapshot_aarch64_v1.borrowed_operations --compiler /absolute/fixed/compiler --output /absolute/new/operations
```

The two platform emitters use the existing direct-target API and must actually execute their original constructor cases. After obtaining the actual HIA-built owner object and reader image, link them on Linux AArch64:

```sh
python3 -B -m hia.platform.worker_journal_ingress_snapshot_aarch64_v1.build --owner /absolute/actual-hia-owner.o --reader /absolute/actual-hia-reader-image.elf --operations /absolute/new/operations/result.json --output /absolute/new/native-link
```

The linker requires all five fixed original operation artifacts and their complete bounded references, Core files, and receipts. It localizes only internal helper symbols, preserves every instruction and relocation, checks the twelve original exports and libc-only imports, and binds the complete embedded reader. RX/RW separation, a non-executable stack, RELRO, and all original branch destinations are checked against the actual linked image. Build success alone does not assert semantic qualification or actual constructor execution.

## Required qualification

Run all seven original Rust methods without changing test bodies, all sixteen original ownership compile refusals, and all four C11/C++17 callers. Retain the original 60-second per-command budgets, complete serde and UTF-8 comparisons, safe parallel reads, same-read precedence, admitted raw-history boundary, and owned-error lifetime after source unlink and native release.

The entry fixture separately checks all twenty-one refusal cases for each of the five operations, with complete caller-memory canaries. It compares fourteen small/empty/adjacent calls per operation against the original bounded Core and exercises each of the three actual extents above one MiB, retaining the original bounded rejection. Preserve actual failures and both profiles; do not replace an old failed run with a later result.

The published qualification must include source identity intervals, exact original test functions and inputs, actual ELF/objects, commands, raw streams, runtime witnesses, and lossless reconstruction of retained originals. This source definition does not declare whole Ingress transport, Cargo selection, whole Worker/Node/chain completion, compiler self hosting, activation, or Rust retirement.
