# Disposable PNW1 FullLimb transcript-tile differential

This opt-in test executes the real FullLimb and scalar verifier against the seven admissible signed packets in GitHub Actions artifact 15839417689, SHA-256 `087384c54b2b72caae75cad17ac85451eaaa82076b705e763d898d7c512c2f24`. No archive bytes belong in the repository. It modifies only a local disposable build copy. The original Rust crate still forbids unsafe code; the temporary example executable owns the only FFI call and calls the selected tile once per completed 8×8 tile. The test proves neither Node/Host deployment nor the original four-second service deadline.

Run from a **clean checkout of c4a2b48fe0dfb26ec9afe5645dadec389bc39c49** using the driver at its absolute path in a different checkout. Set the exact Rust 1.95.0 on PATH and fetch the existing lockfile dependencies first. Set `HIA_TOOLCHAIN_ROOT` to the stock Hepta checkout pinned in `hia/toolchain.lock.json` and run `python3 -B hia/tools/bootstrap.py --output "$BOOTSTRAP_ROOT"` from the frozen checkout. Set `HIA_NATIVE_COMPILER` to the compiler path returned by the bootstrap and `HIA_NATIVE_COMPILER_SHA256` to `87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`. Use a fresh result directory outside both checkouts.

```sh
env -u PYTHONOPTIMIZE PYTHONPATH="$FROZEN_CHAIN_CHECKOUT" \
  python3 -B "$DRIVER_CHECKOUT/hia/tests/check_w1_in_verifier_differential.py" \
    "$OFFICIAL_PACKET_ARCHIVE_ZIP" "$FRESH_OUTPUT"
```

The driver first runs the original top-level PoN work unit tests against a blob-verified source copy with the existing lock. It then compares byte-exact packet round trips, every 256-byte transcript fragment and its input frame, the final verified product/ticket, callback order, and six cancellation positions per archival packet. Both native backends must satisfy those checks. A selected native refusal fails the fixture; it does not retry in Rust. Preserve the result JSON and raw stdout/stderr, and keep the archive private if the source artifact is access-restricted.
