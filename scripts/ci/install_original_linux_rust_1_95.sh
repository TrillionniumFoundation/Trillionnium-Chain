set -euo pipefail
toolchain=1.95.0-x86_64-unknown-linux-gnu
rustup toolchain install "$toolchain" --profile minimal --component rust-src
rustc_bin="$(rustup which --toolchain "$toolchain" rustc)"
cargo_bin="$(rustup which --toolchain "$toolchain" cargo)"
test -x "$rustc_bin"
test -x "$cargo_bin"
rustc_dir="$(dirname "$rustc_bin")"
test "$rustc_dir" = "$(dirname "$cargo_bin")"
printf '%s\n' "$rustc_dir" >> "$GITHUB_PATH"
printf 'RUSTUP_TOOLCHAIN=%s\n' "$toolchain" >> "$GITHUB_ENV"
export RUSTUP_TOOLCHAIN="$toolchain"
export PATH="$rustc_dir:$PATH"
test "$(command -v rustc)" = "$rustc_bin"
test "$(command -v cargo)" = "$cargo_bin"
rustc -Vv
cargo -Vv
