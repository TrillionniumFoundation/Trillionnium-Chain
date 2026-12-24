# NDS1 AArch64 borrowed-slice platform

This increment adds the tested Linux AArch64 directory-sync transport, an explicit borrowed-slice ABI adapter, a three-object static producer, and a standalone Rust bridge. It uses the fixed published parent `2c5bb70f5b6f5eeacf8902cd44a0b8482e5689b6`.

The new profile is `trnm.node-directory-sync.direct-aarch64-borrowed-rust-slices.v1`. It accepts valid Rust slices through six AAPCS64 words and invokes the unchanged fixed Core. It checks nonempty null pointers, lengths above `isize::MAX`, unsigned address overflow and overlap. Zero-length slices, including null and non-null pointers, retain the original empty-input business result order. Numeric checks do not establish allocation validity: the Rust caller must supply live, valid, disjoint borrows.

The transport preserves the original semantic action numbers 257, 74 and 3 and maps them to Linux AArch64 syscalls 56, 82 and 57. It retains raw kernel returns, the original error priority and descriptor cleanup.

## Actual native qualification

The fixed Linux AArch64 container ran as UID 501/GID 20, with networking disabled, two CPUs, 2 GiB and a 256-process limit. The image digest is `sha256:8cac439f94b48a43483ffcfb5cb724dddf762f7e22e1a8638d60d43a0357fdee`. QEMU was not used; this does not assert bare-metal execution.

All 44 recorded commands completed naturally with exit zero:

- All 8,951 original vectors, including the two original wide vectors, matched complete after-images with input and mutable guards.
- The unmodified product assembly ran 128 filesystem cases. A separate test-only observer ran the same 128 cases and passed the unchanged trace verifier.
- All eight original Rust tests passed, including the 17 MiB + 257-byte path (17,826,049 bytes), full-width errno handling, descriptor ownership and unchanged filesystem identity.
- All seven original verifier negative tests passed.
- The new ABI rejected 21 invalid geometry cases and preserved 12 empty-range cases and two adjacent non-overlapping cases.

Four executable images retain complete code and call-target proofs. The public and Rust images contain all three product objects: 30,204 text bytes and all 74 CALL26 relocations. The vector image uses the two relevant objects and 73 calls. The observer changes one undefined callee name in a test-only object; the unmodified product assembly is exercised separately.

## Source and qualification boundaries

The six new source files and three metadata artifacts match the actual build. Seventeen existing HIA, compiler, contract and test inputs match the fixed parent. The original HIA, stock toolchain helper, direct-target API, both locks, original Rust test body and existing Cargo selection remain unchanged.

The original direct `f0` and `nc_errno` machine code remains in the retained raw object and adapted Core. The old bounded 1 MiB profile has separately retained prior qualification. It was not rerun or inherited as qualification for this new borrowed profile. Standard symbol visibility changes, the complete symbol/section inverse, every relocation and the unmodified allocated bytes are archived.

This publication exposes a standalone platform and producer. It does not activate a Node Cargo profile or qualify the whole Node, Worker, blockchain, self-hosted compiler or hosted CI. Nine global gates remain open and retired packages remain zero.

The static-build R1 section-index refusal, qualification R1 empty-NOBITS observer refusal and qualification R2 non-UTF8 fixture refusal on the host-mounted filesystem remain failures. R3 used the unchanged original fixture on native Linux temporary storage and completed the full suite. The first publication attempt then failed the original whitespace check because the ELF checker ended with one extra blank line. Candidate R4 removed only that byte, with every function body and complete Python AST unchanged, generated fresh source-bound metadata and repeated all 44 commands successfully. The complete native archive remained byte-identical; both the R3 success and publication refusal remain archived.

## Evidence

- [Profile and build contract](../../platform/node_directory_sync_v1/AARCH64_PROFILE.md)
- [Scope and source identities](summary.json)
- [Unmodified native-build report](native-build-report.json)
- [Unmodified qualification report](qualification-report.json)
- [Complete artifact index](artifact-index.json)
- [Lossless originals, objects, ELF images, command streams and inverses](artifacts.tar.xz)

The verifier stream is explicitly composed from three actual R3 observations: the bounded subset of the original vector execution, the observer filesystem traces and four new-profile ABI status classes. It is not labelled as a single-process run or a replay of the old bounded wrapper.
