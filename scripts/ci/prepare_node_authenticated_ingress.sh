#!/usr/bin/env bash
# Prepare one fresh mandatory Node qualification stage without changing profiles.
set -euo pipefail
case "${TRNM_NODE_AUTH_STAGE:-}" in
  original|default|native|compare) ;;
  *) printf '%s\n' 'unknown mandatory Node qualification stage' >&2; exit 2 ;;
esac
: "${RUNNER_TEMP:?}"
: "${GITHUB_WORKSPACE:?}"
: "${GITHUB_ENV:?}"
: "${GITHUB_PATH:?}"
: "${TRNM_EXPECTED_SOURCE_SHA:?}"
if [[ ! "${GITHUB_RUN_ID:-}" =~ ^[0-9]+$ || ! "${GITHUB_RUN_ATTEMPT:-}" =~ ^[0-9]+$ ]]; then
  printf '%s\n' 'invalid current run identity' >&2
  exit 2
fi
python3 scripts/ci/verify_ci_source.py --kind head --expected-head "$TRNM_EXPECTED_SOURCE_SHA"
git switch -c "feature/chain-hia-node-auth-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}-${TRNM_NODE_AUTH_STAGE}"
bash scripts/project-preflight.sh
mkdir "$RUNNER_TEMP/hia-node-ingress-observations"
printf 'TRNM_CI_RECEIPT_DIR=%s/hia-node-ingress-observations\n' "$RUNNER_TEMP" >> "$GITHUB_ENV"
python3 scripts/ci/verify_ci_source.py --kind head --expected-head "$TRNM_EXPECTED_SOURCE_SHA" --output "$RUNNER_TEMP/hia-node-ingress-observations/source-before.json"
rustup toolchain install 1.95.0 --profile minimal
node_rustc="$(rustup which --toolchain 1.95.0-x86_64-unknown-linux-gnu rustc)"
test -x "$node_rustc"
printf '%s\n' "$(dirname "$node_rustc")" >> "$GITHUB_PATH"
printf 'RUSTC=%s\nRUSTUP_TOOLCHAIN=1.95.0-x86_64-unknown-linux-gnu\n' "$node_rustc" >> "$GITHUB_ENV"
printf 'CARGO_HOME=%s/hia-node-ingress-cargo-home\n' "$RUNNER_TEMP" >> "$GITHUB_ENV"
printf 'PYTHONPATH=%s/chain:%s/hia-toolchain\n' "$GITHUB_WORKSPACE" "$GITHUB_WORKSPACE" >> "$GITHUB_ENV"
mkdir "$RUNNER_TEMP/hia-node-ingress-cargo-home"
