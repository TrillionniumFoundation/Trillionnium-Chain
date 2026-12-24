# Four Node validation platforms on Linux AArch64

This increment publishes the tested path, guard, marker and schema validators on the fixed parent `2c5bb70f5b6f5eeacf8902cd44a0b8482e5689b6`. Eleven new platform sources and three generated metadata files provide an eight-object archive. Existing Cargo selection and the original x86-64 producers remain unchanged.

The explicit profile is `trnm.node-init-validation.direct-aarch64-borrowed-rust-slices.v1`. It calls the unchanged fixed Core through six AAPCS64 argument words and a separate result word. The adapter checks nonempty null pointers, lengths above `isize::MAX`, address overflow and overlapping nonempty spans. Empty slices, including null empty slices, retain the original business-result order. Address geometry does not prove allocation validity: the caller must provide live Rust borrows with the required exclusive mutable ownership.

## Actual native qualification

The fixed Linux AArch64 container ran as UID 501/GID 20 with networking disabled, two CPUs, 2 GiB and a 256-process limit. Its image digest is `sha256:8cac439f94b48a43483ffcfb5cb724dddf762f7e22e1a8638d60d43a0357fdee`. QEMU was not used. These records do not assert bare-metal execution.

All 45 recorded commands completed naturally with exit zero:

- All 41 original Rust tests passed: path 7, guard 8, marker 19 and schema 7. The set contains 35 top-level tests and six original nested tests.
- The unchanged marker suite includes its original full 17 MiB context case, error ordering, exact byte comparison, borrowed-file offset and ownership checks.
- Across the four ABI adapters, 84 invalid-geometry cases were rejected, 48 empty-range cases preserved the original results, and eight adjacent non-overlapping cases passed. Invalid cases preserved their canaries.
- Five executable images have complete object and call-target evidence. The geometry executable contains all eight objects, 55,720 text bytes and every one of the 157 product CALL26 relocations. Each original Rust test executable contains its two corresponding product objects.

The marker suite also uses separately built and qualified real I/O. Its inputs include the original io-step, marker-step and io-sys objects. The actual marker test executable retained io-step and io-sys; marker-step was not retained in that image. That distinction is recorded in the original loaded-object proof.

Compilation dependencies, compiler and linker versions, Rust sysroot inputs, dep-info, link maps, runtime libraries, original command records and complete executable images are preserved in the archive.

## Source and ABI boundaries

Thirty existing HIA, contract, compiler and test inputs match the fixed published parent. Eleven new source files match the exact native build and qualification. The original HIA, stock compiler helper, direct-target API and both locks remain unchanged. The four Rust platform copies change only the architecture guard and corresponding diagnostic text; their business functions and tests retain the original bodies.

The original bounded wrappers and scalar wrapper machine code remain in the raw and adapted objects. Standard symbol visibility/name changes have complete before/after object records; every allocated code byte and relocation is checked. This new borrowed ABI does not inherit the qualification of the earlier bounded 1 MiB wrapper.

This publication qualifies these standalone components. It does not activate the aggregate Node Cargo profile, qualify the whole Node or Worker, close the blockchain's global gates, or claim a self-hosted compiler or hosted-CI pass. Nine global gates remain open and retired packages remain zero.

## Retained failed observations

The first emission observer rejected the schema object's additional scalar exports after all four original objects had been emitted; those exports were retained and explicitly bound in the corrected observer. The first qualification attempt selected Rust edition 2024 in its external runner and failed before running any Rust test. The runner was corrected to the original workspace's edition 2021. The next container launch used an incorrect read-only dependency mount and failed before executing the container program. The final attempt used the unchanged product sources and corrected external controls and completed the full suite. All three failed observations and original API streams remain archived.

## Evidence

- [Borrowed ABI and build contract](../../platform/node_init_validation_aarch64_v1/AARCH64_PROFILE.md)
- [Exact scope and source identities](summary.json)
- [Unmodified native build report](native-build-report.json)
- [Unmodified component qualification report](qualification-report.json)
- [Complete artifact index](artifact-index.json)
- [Lossless original sources, objects, executable images, commands and inverses](artifacts.tar.xz)
