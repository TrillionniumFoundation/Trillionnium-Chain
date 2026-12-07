# Native raw release preparation for public facts

The same raw preparation controller has a separately named capsule entry.
It accepts the unchanged RLFR0001 raw triple and reuses its existing
preparation checks and private arena. It publishes a u64 LE extent followed
by RLFP0001, already parsed context145 and statement201 projections, and
the exact original RLF2P001 output. It requires 140800 scratch bytes and
preserves scratch suffix. The entire output is unchanged on failure.
The legacy raw preparation entry continues to emit its original RLF2P001
layout without the projections.

Pass the published full capsule directly to the linked public-result
verifier. The caller only transfers exact bytes, and no host reconstruction,
subject reparse, or metadata append is needed. The verifier then recomputes
the binding and verifies both phases before publication; preparation does
not verify signatures or grant trust. There are still two native calls,
not a single binary containing the full raw pipeline. The test compares
the 402 result bytes with the actual retained Node library, and checks
legacy bytes, capacity, wrong pins, malformed bytes and corrupted commit.
