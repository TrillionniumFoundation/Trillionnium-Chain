#!/usr/bin/env python3
"""Require the complete exact-name M05 download set before original unpack."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from hia.tools.qualify_node_pool_ci import lineage


def require_roster(root, environment=None):
    identity = lineage(environment)
    suffix = "{git_head}-{run_id}-{attempt}".format(**identity)
    expected = {f"hia-node-pool-{kind}-{suffix}"
                for kind in ("smoke", "boundaries", "capacity", "cross")}
    if root.is_symlink() or not root.is_dir():
        raise ValueError("M05 predecessor download root is not a real directory")
    if {entry.name for entry in root.iterdir()} != expected:
        raise ValueError("M05 needs exactly four predecessor directories from this source/run/attempt")
    for name in expected:
        directory = root / name
        for path in (directory, directory / "artifact"):
            if path.is_symlink() or not path.is_dir():
                raise ValueError("M05 predecessor and artifact must be real directories")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Expected one M05 predecessor download directory")
    try:
        require_roster(Path(sys.argv[1]))
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from None
