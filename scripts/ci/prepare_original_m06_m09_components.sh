#!/usr/bin/env bash
# Shared unchanged M06/M09 setup keeps the workflow within hosted file limits.
set -euo pipefail
python3 -B -m scripts.ci.prepare_original_m06_m09_oracles \
  --general-cargo-events "$RUNNER_TEMP/original-rust-build.jsonl" \
  --general-target "$RUNNER_TEMP/original-rust-values" \
  --output "$RUNNER_TEMP/m06-m09-original-oracles" \
  --github-env "$GITHUB_ENV"
