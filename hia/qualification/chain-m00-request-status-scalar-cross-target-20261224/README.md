# RequestStatus public scalar fragment cross-target observation

Original public Chain source at commit
`1b25848bf5db26fa990039872fc076c0617745c1` was used to build the unchanged
default `trnm-types` crate with the locked Rust 1.95.0 toolchain on x86-64
and AArch64. Seven original RequestStatus tests passed on each architecture,
with AArch64 execution through the exact pinned QEMU userspace runner.

The exact unmodified `rs_terminal`, `rs_can` and `rs_flags` declarations
were extracted as a finite scalar Core fragment. The reviewed LLVM compiler
emitted x86-64 and AArch64 native objects; the original stock Direct compiler
also emitted a separate x86-64 object. Executing all three reproduces the
original Rust public flags, terminal classifications and allowed transitions
for all 49 ordered pairs of the seven actual enum states (14 allowed).
A further 69,696 scalar input pairs per backend compare the complete
four-word records. Invalid enum values in that larger corpus are explicitly
HIA scalar-domain controls; they are not described as original Rust enum API
inputs.

All three scalar streams are byte-identical. The raw public request inputs,
original output, scalar outputs, source fragment, original adapter, native
objects, LLVM IR and reviewed compile receipts are retained in the archive.
Actual executable identities and raw build/test stream identities are recorded
in the report; host-locator-bearing executables are retained privately rather
than included.

The genuine original composed byte f0 remains unqualified: the reviewed
experimental borrowed-buffer backend refused the mixed scalar-export contract
on both target settings. No guard, source producer, stock platform pin, or
ordinary selected consumer was changed. The AArch64 observation uses QEMU,
not physical ARM64. This is a finite pure-value scalar observation, not
production, parser, Node, queue-owner, security or whole-chain qualification.
