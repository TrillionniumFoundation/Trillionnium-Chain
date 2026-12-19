# Raw Release Finality V2 phase certificate projection

The kernel consumes one exact canonical JSON phase certificate, including
up to 32 nested votes, both phase names, canonical u63 views and lowercase
fixed-width hex. It does not normalize input; typed validation still owns
pins, roster/quorum, duplicate/order rules, and strict signature checks.

Scratch requires 5720 bytes. Success publishes the u64 LE vote count, one
80-byte enclosing body, and 176 bytes per vote. Each body contains phase
and view as u64 LE, then context and statement digests. Each vote appends
32 signer bytes and 64 signature bytes. Input and output/scratch suffixes
remain unchanged. Refusal preserves output: status 1 is private syntax
or projection refusal, 2 is capacity. Private syntax errors do not claim
the original malformed error classification.

Tests compare raw retained and mutated phases via the original locked Rust
release verifier and actual native parser-to-typed-verifier results on both
pinned emitters. This is not a complete raw bundle reader or release owner.
