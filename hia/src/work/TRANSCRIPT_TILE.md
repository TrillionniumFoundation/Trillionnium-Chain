# W1 transcript tile candidate

This is an isolated arithmetic candidate for the bounded split-limb
dot product used inside the existing W1 FullLimb verifier. It has no Host,
validation, hashing, progress, scheduling, admission or chain authority.
No ordinary Rust verifier or production caller selects it.

The single borrowed-buffer call takes exactly 768 bytes: an 8×8 row-major
left tile, eight contiguous rows of the transposed right tile, and 64
row-major prior accumulator words. All words are four-byte little-endian
canonical field integers. The successful result is the complete 256-byte
next accumulator fragment, in the original row-major transcript order.
Scratch is not read or written. Shape, output extent, and then all 192
input words are checked before any write. Refusals are 100 (input extent),
102 (output extent), and 103 (noncanonical field word). Exact output
size is required; no truncation or publication on refusal.

For each cell, let B = 2^32 and Q = B − 5. Each of eight products fits an
unsigned 64-bit word. Add the low halves and canonical prior into L < 9B,
and the high halves into H < 8B. Replacing B with 5 modulo Q gives
S = L + 5H < 49B. A second fold gives
F = (S mod B) + 5 floor(S/B) < B + 240 < 2Q. Thus one conditional
subtraction yields the canonical remainder, and no accumulator actually
wraps. This mirrors the exact current Rust `maintenance_limb::dot8`.
The single ABI call computes a tile, not 64 separate native dispatches.

`python -B -m unittest hia.tests.test_w1_transcript_tile` checks seeded and
edge arithmetic against the extracted identity-bound Rust function and a
separate unbounded-integer remainder, plus extent and noncanonical
refusals and unchanged scratch/output controls.

The opt-in historical fixture runner reads the immutable official Actions
artifact 15839417689, checks its whole ZIP identity, and uses the exact
seven recorded packets in order:

```sh
python -B -m hia.tests.check_w1_transcript_tile_archive \
  --artifact-15839417689 /path/to/official-artifact.zip --output /new/physical/output
```

With pinned offline Cargo and HIA inputs present, that runner compiles a
temporary original Git workspace. Its reversible observer alone records
the two operand tiles, prior, and exact bytes already produced by Rust.
It calls the original packet codec and FullLimb verifier, checks the
original scalar verifier and cancellation at three original tile
boundaries, then compares all 3,584 HIA fragments to the original capture.
Native calls do not substitute for those verifiers. The ABI fixture does
not verify block admission, modify a deadline, simulate a host, or prove
four-second service acceptance. No native full-proof success is claimed.
