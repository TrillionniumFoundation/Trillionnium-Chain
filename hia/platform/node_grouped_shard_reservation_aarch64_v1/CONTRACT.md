# Linux AArch64 grouped-shard reservation profile

This profile connects the existing ordinary Node grouped-shard reservation call
to the same HIA kernel used by the x86-64 profile. It does not commit an allowance
or mutate a reservation owner. The complete retained Rust method remains the
reference for the ordinary Node tests.

## Selection and machine identity

Selection requires the existing explicit
`hia-node-grouped-shard-reservation-native` Cargo feature and
`TRNM_NODE_GROUPED_SHARD_RESERVATION_PROFILE=aarch64-direct`.
Both Cargo `HOST` and `TARGET` must be `aarch64-unknown-linux-gnu`, with Linux,
little-endian, 64-bit target properties. Other profiles, a profile without its
feature, cross-host selection, and unsupported targets are refused. The existing
`selfhost` selection continues to require native Linux x86-64 and its original
fixed machine archive.

The new producer invokes the unchanged `hia.tools.direct_target` API at Hepta
commit `62649f3b05e84ef1309837de52958ca6df8fb923`, tree
`189b18b3532ac745743e4deed2d560ec10250f27`. The original adapter verifies the clean
compiler checkout and its complete compiler-source identities. This is the
official direct AArch64 backend; it is not the f33 self-hosted x86 compiler.
The HIA kernel source remains `node_grouped_shard_reservation_v1/step.hepta`.

The original emitted object is exactly 9,168 bytes with SHA-256
`b0dca7a97bc9635bb6149fc67b620d0fb2535cac6a91d839bfdf20c605792566`.
It is a little-endian ELF64 relocatable AArch64 object, machine number 183.
LLVM objcopy only renames `f0` to
`trnm_node_grouped_shard_reservation_hia_v1`. The 7,896-byte `.text` remains
byte-for-byte identical, with SHA-256
`63e69760c7d2eb52bf1d96a83cd3eb70f8a35a329bbbe02902fb824bd6010f7a`.
The renamed object is exactly 9,200 bytes with SHA-256
`fe553b8fa4a4c40f84b8f4c31e51da187daf487e81ad25309485fdf1278eb9ea`.
The deterministic single-member archive is exactly 9,478 bytes with SHA-256
`3044d6b7a4a0dd2ceee14cb37d311333fcf95e7708a23f5de0980726ec2bd895`.
These independently observed identities are required by both producer and Rust
build guard. Packaging tools do not generate or translate the HIA instructions.

The sole public definition is the renamed reservation entry point. The sole
runtime import is `abort`, the backend's trap entry supplied by the ordinary C
runtime. The build guard decodes the fixed archive and ELF symbol table and
requires exactly these two symbol sets. It does not permit an arbitrary import
list. There are no retained caller pointers or reservation callbacks. The
existing x86-64 selfhost object continues to have no runtime imports.

## Borrowed-buffer ABI

The C entry accepts three disjoint synchronous pointer-and-length pairs: input,
output and scratch. Input encoding is exactly 72 bytes and successful output is
exactly 32 bytes, both little-endian. The complete encoding and arithmetic order
remain those of the existing x86 contract. The cache amount is copied without
charging it again. Arithmetic overflow is checked before the three final limits.
Core results are zero for success, one for size overflow, two for reservation
limits, and 102 for a rejected core buffer extent.

The AAPCS64 wrapper returns `(ABI_status << 32) | Core_status`. Its bounded extent
is 1 MiB per span. Wrapper statuses are one for an excessive extent, two for a
null nonempty span, three for a wrapped address range, and four for overlapping
mutable loans. Wrapper refusal precedes reads or stores through those loans.
The Rust adapter passes private, valid, disjoint arrays, verifies every input,
scratch, output guard and unused tail, and requires refused output to remain
unchanged. It matches the entire 64-bit status. A nonzero high word or any unknown
status maps to `NativeContract`; it is never masked into an ordinary business
status. Successful output must satisfy used <= allowance <= limit for all three
domains and preserve the exact cache amount. There is no silent Rust fallback.

## Source publication

The new manifest binds all 29 declared current source files, including both
profile guards, the shared Rust adapter, the unchanged original Node methods,
the original compiler adapters and target lock, the new producer, this contract,
and the ABI client. The two generated ARM outputs are excluded from this source
domain. Compiler source identities remain in the complete original producer
receipt. Physical observations, output locations and current HEAD are evidence
fields and are not embedded in the stable source manifest.

The producer requires a fresh external output directory, runs the original dev
preflight, calls the original direct backend, checks the object and closed symbol
sets, packages the exact machine bytes, and reads back every source and packaging
tool with full physical identity. It emits a new manifest and hex archive into
that external directory. It does not install either output into the repository.
Its success status is `EMITTED_AARCH64_NOT_EXECUTED`.

The existing x86 producer's source roster is extended by the actual new Rust
module which the shared dispatcher imports. Its fixed compiler, original object,
renamed object and machine archive remain unchanged. Its current manifest must
be produced by the original x86 producer on the final source; copying an older
manifest is not sufficient source admission.

## Execution evidence

The ABI client retains the exact 23 literal requests, 750 cross-product requests
and nine live-buffer shapes from the original 782 common functional cases. It
also retains the five original numeric wrapper cases and adds 18 explicit ARM
wrapper boundary cases. These are 805 separately counted calls per optimization
level. Cases cover rejection without output writes, exact limits, overflow
priority, address wrapping, all three loan extents, mutable aliases, empty loans
and adjacent half-open spans.

Actual QEMU user-mode execution of the genuine ARM archive has passed these 805
cases at O0 and O2. This is functional instruction evidence on an x86 host. It
does not certify execution on real ARM hardware or replace the complete original
Node Cargo tests. Native qualification still requires a real Linux AArch64 host,
the original seven baseline Node methods, those same seven methods plus all four
HIA differential methods under the selected feature/profile, strict Clippy,
formatting, and source/profile refusal controls. Every failure and its original
streams must be retained. No hardware, whole-Node, final-commit, deployment or
production-activation claim follows from object emission or this contract.
