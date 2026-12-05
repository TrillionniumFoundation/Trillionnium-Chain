"""Repository-owned no-network child for the private hosted Worker flush test."""
import os
from pathlib import Path
import sys


def main():
    if len(sys.argv) not in (6, 7):
        return 64
    directory, action, task, *tail = sys.argv[1:]
    owned = Path(directory)
    scratch = Path(__file__).resolve(strict=True).parent
    if (not owned.is_absolute() or owned.resolve(strict=True) != owned
            or owned.parent.parent != scratch or not owned.parent.name.startswith("owned-flush-run-")
            or owned.name not in ("0", "1") or owned.is_symlink()
            or task != ("109" if owned.name == "0" else "110")
            or not (owned / "ingress.jsonl").is_file()):
        return 64
    if action == "commit" and tail == ["fixture", "fixture-commit", task]:
        rc = 9
    elif action == "reveal" and tail == ["fixture-reveal", "fixture-salt"]:
        rc = 0
    else:
        return 64
    # Create exactly one fresh witness per invocation. A retry or repeated
    # launch fails instead of inflating evidence.
    witness = owned / (action + ".entered")
    fd = os.open(witness, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as output:
        output.write(f"{action} {task} {rc}\n")
    if action == "reveal" and task == "109":
        print("tx_hash=0xBEEF5678", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
