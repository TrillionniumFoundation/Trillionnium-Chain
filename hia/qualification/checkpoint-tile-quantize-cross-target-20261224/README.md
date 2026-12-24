# Checkpoint tile quantization cross-target value observation

Exact original public test corpus at Chain commit
`1b25848bf5db26fa990039872fc076c0617745c1` covers every 16-bit BF16 encoding
and 4,364 selected F32 exponent/mantissa, half-step tie and deterministic
boundary cases. The exact unchanged original Rust pure quantization
declarations (type alias, require, quantize), existing forwarding witness
and existing reference adapter were compiled for x86-64 and AArch64. This
is a finite value reference, not execution of the complete checkpoint
material owner or its original full dependency graph.

The exact registered HIA composed private f0 remains unchanged. It admits
the existing reviewed borrowed-buffer LLVM experimental compiler with no
scalar-export exception; the separate stock Direct x86-64 compiler is also
used. Both x86-64 compilers and genuine AArch64 objects under pinned QEMU
userspace replay reproduce all 69,900 original signed-value/status records
byte-for-byte. Each backend executes 18 original corpus batches and the six
original malformed or insufficient-output cases. Input, output tails,
scratch and surrounding canaries stay intact in every tested case. Original
BF16 nonfinite count remains 256.

Public raw stimuli and complete output streams, exact public source
fragments, compiler objects, LLVM IR and reviewed receipts are retained.
Executable identities are preserved without publishing host-locator-bearing
binaries. No compiler guard, production/default profile, owner or stock
target pin changed. QEMU is not physical ARM64 or whole-chain qualification.
