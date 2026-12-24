#!/usr/bin/env bash
# Shared verbatim source admission for native component jobs.
set -euo pipefail
python3 scripts/ci/verify_ci_source.py --kind head --expected-head "$TRNM_EXPECTED_SOURCE_SHA" --output "$RUNNER_TEMP/hia-observations/source.json"
bash scripts/project-preflight.sh --audit
python3 hia/tools/check_migration.py
printf 'HIA_TOOLCHAIN_ROOT=%s/hia-toolchain\n' "$GITHUB_WORKSPACE" >> "$GITHUB_ENV"
