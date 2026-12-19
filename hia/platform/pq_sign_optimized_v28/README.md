# Explicit optimized signing authority V28

This additive module composes two reviewed source transformations of the frozen
V24 ML-DSA-65 authority: public NTT twiddle selection through two 16-entry trees,
followed by expansion of five checked scalar leaf bodies. The transformation
order is explicit. The original V24 sources and V27 integration are unchanged.

`authoring/derive.py` binds the original source and both transformation generators.
The twiddle generator compares all 256 low bytes and 44 representative high-bit
inputs through the original Core interpreter. The scalar generator preserves
the actual typed operations and traps, renames local values, and expands only
the 35 remaining calls to its five admitted leaf functions. It does not change
buffer operations, random sampling, rejection order or matrix-cache lifetime.

The authority has 127 functions, 1,408 blocks and 7,596 operations. The diagnostic
closure has 84 functions, 969 blocks and 5,549 operations. Fixed limits remain
128 functions, 1,536 total blocks, 8,192 operations and 256 blocks per function.
The existing 162,056-byte private work extent and its complete wipe remain part
of the observed lifecycle contract.

## Explicit production linkage

`owned_qualify.py` binds this module's exact authority bytes and builds the actual
V24 HIA owner, optimized auth, original verify and original profile objects.
It checks all four objects in both the plain production image and the separate
allocation/extent observer image. Public exports and the 16 private lifecycle
calls per backend remain unchanged. No observer object is linked into the plain
production image.

`qualify.py` creates a fresh original Cargo target, runs the complete original
231-test crypto roster, builds the real production rlibs, and invokes a separate
Rust adapter. Both native backends execute their complete 50-case owned corpus
before original outputs are produced. The expected extent remains 2,350 actual
owned calls, 200 signatures and 32 private lifecycle calls. This code specifies
the acceptance conditions; only actual retained passing executions qualify it.

`readback.py` checks retained raw command streams, original source/library bytes,
all native linked text/relocations, signature pairs, failures and cleanup. It
requires the distinct V28 schema, source hash and census. An old V24 success
cannot stand in for this authority. The normal `debug/libtrnm_crypto_primitives.rlib`
production output is retained at its actual path.

## Scope

The private diagnostic uses fixed-CPU alternating ABBA/BAAB quartets. Each image's
sealed fd and loader handle remain live until all calls finish; actual entry
addresses are bound to their mapped file inodes and retained source hashes.
The earlier fd-path alias counterexample and affected observations are retained
as invalid comparisons, separate from corrected measurements.

Bounded signing improvement does not certify the 250 ms complete Witness path,
the default Node construction path or whole-chain retirement. Those claims stay
false until their own actual executions close the corresponding requirements.
