# W1 normal verifier reproduction (opt-in, no production activation)

This test directory does not add a Cargo feature, build dependency, lockfile
entry, or production entrypoint to the checked-out project. The driver applies
the included candidate only to a new, blob-checked disposable source copy.
Keep the original signed artifact and generated archive outside the repository.

Inputs:

- A clean checkout of exact Chain commit
  da2e4fc59b42ac976a5050ce7b26a021877f869e, with the full
  `trillionnium/` and `config/` trees available.
- The exact official GitHub Actions artifact 15839417689 (the signed packet ZIP).
- An approved Selfhost archive created by
  `hia/platform/w1_static_abi/check_static_abi.py`. The archive must be
  `libw1_selfhost.a` with SHA-256
  e573f6221de8d2a5f2ad0859e55093e64d307f08d5caa52e802cd1891fb1a5aa.
  That helper can use `original-tiles.raw` emitted by
  `hia/tests/check_w1_transcript_tile_archive.py` on the same official ZIP.
- Rust 1.95.0, the Linux x86-64 GNU toolchain, Python 3.12+, GNU Bash/Coreutils,
  and the original locked Cargo packages already available offline.

```sh
bash hia/tests/w1_normal_entry/replay.sh \
  "$EXACT_CHAIN_CHECKOUT" "$OFFICIAL_PACKET_ZIP" "$APPROVED_SELFHOST_ARCHIVE" \
  "$FRESH_OUTPUT"
```

Add `--prepare-only` to verify the pins and stage the exact candidate without
building or replaying. The full command builds the real crates with standard
Cargo entrypoints, checks that the default executable has no W1 native symbol,
and checks that the feature-enabled ordinary executable binds only the unique
approved provider. It compares archived signed-packet PoN proof results and
cancellation prefixes for the old and explicitly selected verifier APIs.
A separate example with a link-time wrapper counts real native calls and
injects a refusal only for its cancellation/error separation controls. The
ordinary executables have no wrapper. No daemon or network service is started.
The test also fails closed on four changed build inputs and recompiles the
restored configuration. Only the disposable test lock admits the candidate
path package; the frozen source checkout remains untouched.

This is a PoN verifier candidate test, not Node/Host service or four-second
qualification. The adjacent SQLite build witness is not part of the test.

The experimental overlay is kept as a readable array of unified-diff lines
in `candidate.patch.json` to preserve its byte identity. The overlay's
outside-workspace optional path dependency is valid here only for this
disposable full-tree test. Do not apply it to the normal development or
production tree: project rules forbid that dependency layout and some
normal consumers copy only `trillionnium/**`.
