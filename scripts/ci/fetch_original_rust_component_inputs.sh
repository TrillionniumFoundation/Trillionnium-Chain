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
