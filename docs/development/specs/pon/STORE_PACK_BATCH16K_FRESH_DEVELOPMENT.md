# Bounded 16-KiB batch pack: fresh development regression

The explicit opt-in `CellStoreV1::pack_file_batched_16k_until` is the historical source addition represented by Git blob `886661595219f525a575558b5eeab1513c91ff91`. Its preceding store implementation is unchanged. The original `pack_file` path remains the default. The new method uses the existing verified chunk batch and manifest write paths; it does not introduce another writer, accounting authority, release admission, or production activation.

Independent, newly generated development inputs are exercised by:

```sh
cd trillionnium
cargo test --locked -p trnm-data-availability --test store_pack_batched_16k_fresh
```

These tests produce their own deterministic bytes and independent SHA-256 chunk/manifest oracle. They cover tails, one complete chunk, more than eight chunks, repeated content addressing, cold materialization, logical cache accounting, expired and excessive deadlines, invalid context and zero input, and transactional quota refusal. A refusal may leave previously committed complete batches; an incomplete manifest must not be published. The tests deliberately do not claim file-atomic failure, equivalent failure prefixes, a causal speedup, production performance, or release/owner authority.

The unchanged historical positive observer `examples/store_pack_batched_16k_positive_v1.rs` (blob `2dd13e638307ceab99d899995a8b362a86fe1203`) remains opt-in and requires its exact pinned inputs supplied explicitly by the operator. The current tests do not use, reconstruct, or replace those historical input pins, nor do they qualify that historical run. All test cache databases and outputs are fresh temporary files, not repository fixtures. No B09/B12 or production claim is closed by these controls.
