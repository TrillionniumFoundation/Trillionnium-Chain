# Public NTT twiddle candidate V28

This candidate changes only `mp_twiddle` in the exact V24 ML-DSA-65 authority.
The source baseline is commit `38d70ae2c253fcc42db52f05d316fb16ab99b3b6`.
The generated module is a development overlay, not an exact committed or
whole-chain qualification.

## Original semantics and actual call sites

The original `mp_twiddle(index: usize)` casts the argument to `u64` with `wrap`,
reverses exactly eight low bits, and computes `1753^exponent mod 8380417` through
checked multiplication. All higher index bits are discarded by that eight-step
loop. `authoring/derive.py` captures the entire original Core function and both
actual caller identities from the frozen source.

In `mp_forward`, a public group counter starts at zero and increases once per
group as the stage length falls from 128 to 1. The 255 groups use indices 1
through 255. In `mp_inverse`, the counter starts at 256 and decreases once per
group as the length rises from 1 to 128, using indices 255 through 1. Neither
index depends on polynomial values, a secret, a message or rejection sampling.

## Derivation

Write the low byte as two nibbles. The reversed exponent is the sum of the
reversed low nibble shifted four places and the reversed high nibble. Multiplying
the corresponding powers modulo the same modulus produces exactly the original
twiddle. Each 16-entry factor table is obtained by executing the original Core;
the generator does not substitute a host cryptographic implementation.

The new function keeps the original `usize` argument, wrap cast, return type and
trap effect. Two four-level decision trees select the factors. One checked
multiplication and one checked remainder combine them. Every factor lies in
`1..8380416`, so the largest product is `8380416^2`, below `2^64`. The old loop
also stays within those arithmetic bounds. No buffer operation changes.

The generator executes both original and candidate Core on all 256 low bytes
and 44 representative inputs with bits 8, 32, 63 and the full upper 56 bits set.
It retains every actual comparison. A control changes one table value and
requires the original comparison to reject it. Other controls bind the complete
unchanged caller bodies and prevent narrowing the argument or raising budgets.

## Fixed native budgets

The complete authority has 127 functions, 1,408 blocks and 7,510 operations; its
largest function has 114 blocks. The unchanged compiler limits are 128 functions,
1,536 total blocks, 8,192 operations and 256 blocks per function. The separately
registered diagnostic closure has 84 functions, 969 blocks and 5,463 operations.
A single full 256-value decision tree was rejected during design because the
whole authority would exceed the native block budget.

## Validation boundary

The diagnostic compares actual two-backend images on the two preserved seed-74
Witness messages, using fixed-CPU, predeclared alternating ABBA and BAAB groups.
Every raw sample, complete signature, rejection count and private-work cleanup
observation is retained. Sampling profiles are not speed measurements. Previous
V24 original Rust results are clearly labeled existing reference observations;
they are not a fresh V28 original build or execution.

Production adoption requires fresh full original Rust differential signing,
the complete owned API lifecycle and independent readback. The 250 ms Witness
deadline, full Node integration and whole-chain retirement remain separate open
requirements. No performance or whole-Witness closure follows from source
equivalence alone.
