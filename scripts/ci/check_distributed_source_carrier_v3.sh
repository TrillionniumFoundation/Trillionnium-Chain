#!/usr/bin/env bash
# Run current source delivery and unchanged historical guards in their own roots.
set -euo pipefail

carrier_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"
cd "$carrier_root"
test "$(git rev-parse HEAD)" = "${TRNM_EXPECTED_SOURCE_SHA:?exact current commit is required}"
bash scripts/project-preflight.sh --audit

carrier_receipts="${TRNM_CI_RECEIPT_DIR:?external receipt directory is required}/source-carrier-v3"
test ! -e "$carrier_receipts"
test ! -L "$carrier_receipts"
mkdir "$carrier_receipts"

if test -z "${TRNM_CARRIER_RUSTC:-}"; then
  rustup toolchain install 1.95.0 --profile minimal --component rustfmt --component clippy \
    > "$carrier_receipts/compiler-install.stdout" 2> "$carrier_receipts/compiler-install.stderr"
  TRNM_CARRIER_RUSTC="$(rustup which --toolchain 1.95.0 rustc)"
fi
export TRNM_CARRIER_RUSTC PYTHONDONTWRITEBYTECODE=1
"${TRNM_CARRIER_RUSTC%/*}/rustfmt" --edition 2024 --check scripts/source_carrier_v3/runtime.rs \
  > "$carrier_receipts/format.stdout" 2> "$carrier_receipts/format.stderr"
python3 -B scripts/ci/test_distributed_source_carrier_v3.py -v \
  > "$carrier_receipts/controls.stdout" 2> "$carrier_receipts/controls.stderr"

carrier_temporary="$(mktemp -d "${RUNNER_TEMP:?runner temporary directory is required}/trnm-source-carrier-v3.XXXXXXXX")"
carrier_donor="$carrier_temporary/frozen_hia_donor"
carrier_donor_commit=d7624f818394c5d365f5d610dbd125396aa3cf7d
{
  git cat-file -e "$carrier_donor_commit^{commit}"
  git worktree add --no-checkout --detach "$carrier_donor" "$carrier_donor_commit"
  python3 -B scripts/distributed_source_carrier_v3.py paths --repository "$carrier_root" \
    --commit "$carrier_donor_commit" --domain frozen_hia_donor > "$carrier_receipts/donor-paths.txt"
  git -C "$carrier_donor" sparse-checkout set --no-cone --stdin < "$carrier_receipts/donor-paths.txt"
  git -C "$carrier_donor" checkout --detach "$carrier_donor_commit"
} > "$carrier_receipts/donor-checkout.stdout" 2> "$carrier_receipts/donor-checkout.stderr"

python3 -B scripts/distributed_source_carrier_v3.py qualify \
  --expected-head "$TRNM_EXPECTED_SOURCE_SHA" --donor "$carrier_donor" \
  --rustc "$TRNM_CARRIER_RUSTC" --output "$carrier_receipts/qualification" \
  > "$carrier_receipts/qualification.stdout" 2> "$carrier_receipts/qualification.stderr"
TRNM_SOURCE_CARRIER_V3_INVENTORY="$carrier_receipts/qualification/inventory.rs" \
  "${TRNM_CARRIER_RUSTC%/*}/clippy-driver" --edition=2024 --crate-name trnm_source_carrier_v3 \
  -D warnings --emit=metadata scripts/source_carrier_v3/runtime.rs \
  -o "$carrier_receipts/runtime.rmeta" \
  > "$carrier_receipts/clippy.stdout" 2> "$carrier_receipts/clippy.stderr"
cat "$carrier_receipts/qualification/result.json"
