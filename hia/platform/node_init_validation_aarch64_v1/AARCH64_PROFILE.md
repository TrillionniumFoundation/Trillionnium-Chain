# Explicit borrowed-slice Linux AArch64 initialization validators

Profile: `trnm.node-init-validation.direct-aarch64-borrowed-rust-slices.v1`.

This profile adapts the four original path, guard, marker and schema HIA
validators. It does not change their HIA sources, verdict order, Rust business
functions, original boundary tests, or the existing x86_64 producers. The
aggregate Cargo dispatch is a separate integration step.

## Calling convention and ownership

Each public function retains the original six AAPCS64 argument words:
input address/length, output address/length and scratch address/length.
The input is a shared byte borrow; output and scratch are exclusive byte
borrows for the whole synchronous call. A caller must provide valid live
allocations of the stated extents. Numeric address checks cannot establish
allocation validity, lifetime, or concurrent access safety.

Each length is at most `isize::MAX`. Every nonempty span must
have a nonzero address and must not wrap at its end. The three nonempty spans
must be pairwise disjoint. Adjacent spans are permitted. Empty spans may use a
null or nonnull address, and are passed to the unchanged HIA function so that
the original empty-input, malformed-frame and output-capacity order remains
observable.

There is no fixed 1 MiB or 17 MiB payload limit in this profile. The unchanged
direct compiler's bounded `f0` wrapper remains complete in the
adapted Core object and is not the borrowed entry. The original 17 MiB marker
test remains part of the required Rust suite.

The adapter reserves an 80-byte, 16-byte-aligned stack frame, saves x29/x30,
stores the six argument words, and initializes the result word. It calls the
pinned private Core entry with x0 pointing to those six words and x1 pointing
to the result slot. It returns the low 32-bit HIA result with the high bits
zero. ABI geometry failures are distinct: 1, 2, 3 and 4 in the high 32 bits
denote excessive extent, nonempty null, address wrap and overlap respectively.
They occur before a Core call or memory access through a caller span.

## Complete object preservation

Four fixed raw direct AArch64 objects come from the unchanged, separately
locked direct-target API and original HIA files at Git parent
2c5bb70f5b6f5eeacf8902cd44a0b8482e5689b6. Their full text is retained.
Only the private Core entry is promoted and renamed for the new adapter.
The original `f0` wrapper is localized, as are schema's three
original scalar wrappers `ns_min`, `ns_offsets`
and `ns_next`; none of their machine code is removed.

The ELF reader checks the full section roster, allocation flags and bytes,
symbol values/sizes/types/bindings/visibility, local/global table boundary,
relocation target and symbol-table associations, and every CALL26 relocation.
Standard objcopy SHF_INFO_LINK normalization is the only allowed section-flag
change. The complete original and adapted objects, receipts, and bidirectional
inverses are retained. A receipt's archive-facing output coordinate is the
only projected receipt field; the raw receipt remains exact.

The archive contains four adapted Core objects and four borrowed-ABI objects.
Final executable verification binds every complete object's RX bytes and all
relocated calls. The raw Core imports only abort; each borrowed adapter
imports only its corresponding Core entry. Static archive production itself
makes no target-test, full Node, whole-chain, or self-hosted compiler claim.

## Original Rust and external I/O

The additional Rust source copies change only the architecture guard and
its matching diagnostic from x86_64 to AArch64. Original files and every
business function remain unchanged. Standalone fixtures bind these explicit
copies while retaining the original test bodies and source helpers exactly.

Marker validation's original typed test suite also requires the real
initialization I/O implementation, including borrowed-file read_prefix.
A fake reader or a C implementation of the HIA business logic is not an
acceptable substitute. Its qualification records must name the exact I/O
objects used. The path, guard and schema validators do not acquire I/O
authority through this borrowed ABI.

Original global migration, whole Node and whole Worker gates remain separate.
