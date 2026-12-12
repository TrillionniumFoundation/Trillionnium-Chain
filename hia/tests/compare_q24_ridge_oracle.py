"""Compare independently emitted HIA residuals, Python integers, and Rust output."""

import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-dir", type=Path, required=True)
    parser.add_argument("--rust-output", type=Path, required=True)
    args = parser.parse_args()
    native = (args.native_dir / "NATIVE_RESULT.signed-residuals.bin").read_bytes()
    expected = (args.native_dir / "EXPECTED_ABS.bin").read_bytes()
    rust = args.rust_output.read_bytes()
    result = json.loads((args.native_dir / "NATIVE_RESULT.json").read_text())
    assert len(native) == len(expected) == len(rust) == result["valid_count"] * 16
    assert hashlib.sha256(native).hexdigest() == result["valid_signed_residuals_sha256"]
    native_abs = b"".join(abs(int.from_bytes(native[i:i + 16], "little", signed=True))
                          .to_bytes(16, "little") for i in range(0, len(native), 16))
    assert native_abs == expected == rust
    print(json.dumps({"count": result["valid_count"], "all_three_equal": True,
                      "absolute_output_sha256": hashlib.sha256(rust).hexdigest()}))


if __name__ == "__main__":
    main()
