"""Build one object with the explicit pinned direct HIA target contract."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from direct_target import build_direct_target_object


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--target", default="aarch64-unknown-linux-gnu")
    parser.add_argument("--byte-export", action="append", default=[])
    parser.add_argument("--toolchain-root", type=Path)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    if args.receipt is not None:
        if args.receipt.exists() or args.receipt.is_symlink():
            raise FileExistsError(args.receipt)
        if not args.receipt.parent.is_dir():
            raise ValueError("Receipt parent must already exist")
        if args.receipt.absolute() == args.output.absolute():
            raise ValueError("Object and receipt paths must differ")
    receipt, _ = build_direct_target_object(
        args.source, args.output, target=args.target,
        byte_exports=tuple(args.byte_export), toolchain_root=args.toolchain_root)
    encoded = json.dumps(receipt, sort_keys=True, indent=2) + "\n"
    if args.receipt is not None:
        with args.receipt.open("x", encoding="utf-8") as stream:
            stream.write(encoded)
    print(encoded, end="")


if __name__ == "__main__":
    main()
