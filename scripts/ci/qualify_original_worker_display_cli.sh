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
mkdir -p "$RUNNER_TEMP/hia-worker-cli-observations"
qualify() {
  local module="$1" evidence="$RUNNER_TEMP/hia-worker-cli-observations/$2"
  shift 2
  python3 -B -m "$module" "$@" >"$evidence.json" 2>"$evidence.stderr" || {
    cat "$evidence.stderr" >&2
    return 1
  }
  cat "$evidence.json"
}
qualify hia.tests.check_worker_workflow_display_cli worker-cli-display
qualify hia.tests.check_worker_workflow_pull_task_cli worker-cli-pull-task
qualify hia.tests.check_worker_task_state_advance_cli worker-cli-task-state
# Keep the frozen graph above; populate the separately locked current profile.
cargo fetch --locked --target x86_64-unknown-linux-gnu --manifest-path trillionnium/Cargo.toml
qualify hia.tests.check_worker_task_state_normal_cli worker-cli-task-state-normal
qualify hia.tests.check_worker_task_lock_consumer worker-cli-task-lock-consumer
qualify hia.tests.check_worker_ack_append_consumer worker-cli-ack-append-consumer
qualify hia.tests.check_worker_ack_source_pack worker-cli-ack-source-pack \
  --output "$RUNNER_TEMP/hia-worker-cli-observations/ack-source-pack"
qualify hia.tests.check_worker_log_append_consumer worker-cli-log-append-consumer
qualify hia.tests.check_worker_ack_source_pack worker-cli-log-source-pack \
  --with-log --output "$RUNNER_TEMP/hia-worker-cli-observations/log-source-pack"
