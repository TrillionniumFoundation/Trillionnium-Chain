# Fixed-width hash32 canonical text

Candidate portable crypto encoding boundary for
[`trnm-crypto-primitives::decode_hash32`](../../../trillionnium/crates/trnm-crypto-primitives/src/lib.rs)
and its exact-width `decode_fixed_hex::<32>` helper. This is base16 decoding
with the project's lowercase-only canonical form, not a new hash algorithm.
It returns bytes, unlike the status-only [protocol hash validator](../protocol/hash.hepta).
The transfer-local decoder is a separate caller with an already validated span.
The candidate does not replace the signing-key, signature, public-key, point,
small-order, or Ed25519 verification paths and grants no admission authority.

`f0(readbuf, mutbuf, mutbuf) -> u32` uses caller-owned disjoint spans.
Input is raw text bytes. Returned status precedence:

0: exactly 64 lowercase hexadecimal characters; write exactly 32 bytes from the
start of output, preserve remaining output;
1: malformed (odd length or any non-ASCII-base16 character);
2: wrong width (even, all ASCII-base16, but length != 64);
3: uppercase anywhere in otherwise valid 64-byte base16 text;
4: successfully parsed but output capacity below 32.

Status 4 is native ABI-only. Statuses 1-3 preserve exact Rust error categories,
including malformed-before-width and malformed-before-uppercase; nothing is
written on refusal. Empty input is wrong width, not malformed. Scratch remains
unchanged on every path. Invalid UTF-8 bytes are rejected as malformed in the
native raw byte domain; they are outside the Rust `&str` domain.
Like the original wrong-width parser, runtime is bounded by the supplied input
extent rather than a fixed scan count, and no input-sized decoded allocation is made.
The test runner imposes its existing 1 MiB read-only input budget. This candidate
does not promise constant-time processing or handle secret keys; it is a public
hash-text encoding boundary only.

The [native differential test](../../tests/test_crypto_fixed_hash32_text.py)
runs both Direct and pinned Selfhost machine-code paths, compares every output
byte and status against an independently constructed corpus, and verifies
unchanged input, output suffix and scratch (including refusals).
