# Linked raw Release Finality V2 preparation

One bounded native call checks the raw bundle section spans, runs exact
raw committee projection and atomic committee admission, parses trusted and
presented context and statement, derives bound IDs, and parses both exact
raw certificates. No host-provided projections, counts, digests, or
acceptance flags enter this call. Private intermediate buffers are owned
and dropped inside the call.

Input is RLFR0001, then three u64 LE extents for the raw bundle, committee
and context, then their bytes in that order. The private frame is capped
at one MiB. Scratch needs 140800 bytes; its suffix is untouched. Success
publishes a u64 LE length followed by exactly one RLF2P001 paired input.
Refusal preserves output. Controller status 1 is framing, 2 capacity,
3 allocation and 4 inconsistent private projection; native leaf failures
otherwise propagate. These are not original error-class parity claims.

Preparation deliberately does not verify either phase signature. Its
exact output feeds the separate atomic paired verifier, and the test
executes precisely those two native calls per positive fixture. A changed
signature may pass preparation and must fail pair verification. The
pinned self-host has a 128-function limit, and the unoptimized combined
dependency union exceeded it. The partition is not a claim of a single
raw verifier or production trust authority.
