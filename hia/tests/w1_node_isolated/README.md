# Isolated W1 Node checked-packet reproduction

The harness applies an exact five-file overlay from commit
`1309b9fd38d95090447a0e9c5f0dd7b52b52ac87` to a fresh disposable local
worktree. It checks the exact tree, file identities, and unchanged Cargo
lock before building. It does not change active Node sources, default
features, shared History, Submit, production, or any GitHub ref.

Use the pinned Rust 1.95.0 GNU toolchain on Linux x86-64 and preload the
checkout's original locked Cargo dependencies. Use the original GitHub
Actions artifact 15839417689 (run 47326358672) as the signed-packet ZIP.
Keep the ZIP and bundle outside the repository.

The approved bundle is a directory containing these exact files:

| File | SHA-256 |
|---|---|
| `transcript_tile.hepta` | `214a523972340501fdd6cc5b735486bf6856d48ebd58472203e963e221149fa3` |
| `toolchain.lock.json` | `8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71` |
| `libw1_selfhost.a` | `e573f6221de8d2a5f2ad0859e55093e64d307f08d5caa52e802cd1891fb1a5aa` |

Take the first two files from the frozen checkout under `hia/src/work/`
and `hia/`, respectively. Produce the archive following the
[static ABI reproduction](../../platform/w1_static_abi/README.md).
Use canonical absolute paths and a fresh output directory outside the
checkout:

```sh
bash hia/tests/w1_node_isolated/replay.sh \
  "$FRESH_OUTPUT" "$APPROVED_BUNDLE" "$OFFICIAL_ARTIFACT_ZIP"
```

The test invokes the actual Node checked-packet constructors on the
seven original packets. It compares the W1 product, ticket, callback
sequence and exact packet bytes; it also checks that cancellation returns
the original deadline error and that an invalid relation retains the
original error prefix.

This does not execute the fixed Host invocation, daemon, or service
pressure experiment. It is not a four-second qualification, performance
claim, or authorization to install the overlay in the normal chain. The
included optional History admission selector is scaffolding for a
separate isolated Host replay, not runtime-activated business logic.
