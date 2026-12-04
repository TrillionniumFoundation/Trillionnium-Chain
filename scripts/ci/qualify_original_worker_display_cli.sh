#!/usr/bin/env bash
set -euo pipefail
rustup toolchain install 1.95.0 --profile minimal
TRNM_HIA_RUSTC="$(rustup which --toolchain 1.95.0 rustc)"
export TRNM_HIA_RUSTC
rust_bin="$(dirname "$TRNM_HIA_RUSTC")"
export PATH="$rust_bin:/usr/bin:/bin"
export CARGO_HOME="$RUNNER_TEMP/hia-worker-cli-cargo-home"
frozen=f7dc1ba73ad1354af5aa776a4a715b1ac343eb24
test "$(git rev-parse "${frozen}:trillionnium")" = 563bb7e471b3db278d50feceb3cbac7de4ab281a
source="$(mktemp -d "$RUNNER_TEMP/hia-worker-cli-input.XXXXXXXX")"
git archive "$frozen" trillionnium | tar -xf - -C "$source"
(cd "$source/trillionnium"; cargo fetch --locked --target x86_64-unknown-linux-gnu)
python3 -B -m hia.tests.check_worker_workflow_display_cli \
  >"$RUNNER_TEMP/hia-observations/worker-cli-display.json" \
  2>"$RUNNER_TEMP/hia-observations/worker-cli-display.stderr" || {
    cat "$RUNNER_TEMP/hia-observations/worker-cli-display.stderr" >&2
    exit 1
  }
cat "$RUNNER_TEMP/hia-observations/worker-cli-display.json"
