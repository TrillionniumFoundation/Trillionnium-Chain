#!/usr/bin/env bash
set -euo pipefail
# Building the policies above does not download Bench's Clap graph.
# Keep offline mode in the reference tests; prepare the exact existing
# lockfile here, with both successful and failed fetch streams retained.
mkdir -p "$RUNNER_TEMP/hia-bench-observations"
cargo fetch --locked --manifest-path trillionnium/Cargo.toml \
  >"$RUNNER_TEMP/hia-bench-observations/general-cargo-fetch.stdout.raw" \
  2>"$RUNNER_TEMP/hia-bench-observations/general-cargo-fetch.stderr.raw" || {
    cat "$RUNNER_TEMP/hia-bench-observations/general-cargo-fetch.stdout.raw"
    cat "$RUNNER_TEMP/hia-bench-observations/general-cargo-fetch.stderr.raw" >&2
    exit 1
  }

# V0 reference tests intentionally archive their original Rust workspace.
# Its lock predates today's workspace dependency update; prime the same
# Cargo home from the immutable original before the offline build.
frozen_revision=f7dc1ba73ad1354af5aa776a4a715b1ac343eb24
frozen_tree=563bb7e471b3db278d50feceb3cbac7de4ab281a
test "$(git --no-replace-objects rev-parse "${frozen_revision}:trillionnium")" = "$frozen_tree"
frozen_dir="$(mktemp -d "$RUNNER_TEMP/hia-component-v0.XXXXXXXX")"
trap 'rm -rf -- "$frozen_dir"' EXIT
# Archive the already verified subtree. A root-tree archive can prefetch unrelated
# historical blobs in a partial clone before applying its path selection.
# Match the committed regular-file and executable modes exactly.
git --no-replace-objects -c tar.umask=0022 archive --prefix=trillionnium/ "$frozen_tree" | tar -xf - -C "$frozen_dir"
printf '%s  %s\n' 86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e \
  "$frozen_dir/trillionnium/Cargo.lock" | sha256sum --status --check
(
  cd "$frozen_dir"
  cargo fetch --locked --manifest-path trillionnium/Cargo.toml
) >"$RUNNER_TEMP/hia-bench-observations/frozen-v0-cargo-fetch.stdout.raw" \
  2>"$RUNNER_TEMP/hia-bench-observations/frozen-v0-cargo-fetch.stderr.raw" || {
    cat "$RUNNER_TEMP/hia-bench-observations/frozen-v0-cargo-fetch.stdout.raw"
    cat "$RUNNER_TEMP/hia-bench-observations/frozen-v0-cargo-fetch.stderr.raw" >&2
    exit 1
  }
