"""Compose new rotation logic with exact, unchanged initial-owner primitives."""
from pathlib import Path
import argparse
import hashlib

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent.parent
INITIAL = ROOT / "hia/platform/pq_release_owner/owner_linux_x64.S"


def compose():
    raw = INITIAL.read_bytes()
    expected = "2f9bf8cff7bfd50e35bae3957a653dcf20cc6c653a9d67235729f1567f677d79"
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Frozen initial-owner primitives changed")
    source = raw.decode()
    def part(first, last):
        if source.count(first) != 1 or source.count(last) != 1:
            raise ValueError("Initial-owner source boundary changed")
        return source[source.index(first):source.index(last)]
    return ("/* Native rotation reference. Shared primitives are copied byte-for-byte\n"
            " * from the independently pinned, unchanged initial-root owner. */\n"
            + part(".intel_syntax noprefix", "/* All comparison and policy")
            + part("/* All comparison and policy", "PUBLIC trnm_pq_release_kind")
            + part(".type clone_root,@function", "PUBLIC trnm_pq_release_drop")
            + part("/* Original header validation", ".type result_code,@function")
            + (HERE / "rotation_linux_x64.inc").read_text()
            + '\n.section .rodata\nprofile: .ascii "TRNM/Release/PQ/ML-DSA-65/v1\\0"\n'
            + 'checkpoint_domain: .ascii "TRNM/Release/PQ/Checkpoint/v1\\0"\n'
            + '.section .note.GNU-stack,"",@progbits\n').encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = compose()
    target = HERE / "owner_linux_x64.S"
    if args.check:
        if target.read_bytes() != expected:
            raise ValueError("Rotation composition differs from exact native sources")
    else:
        target.write_bytes(expected)
