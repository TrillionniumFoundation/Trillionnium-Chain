"""Stage or verify a bounded current W1 host profile from an exact Git tree.

A retained source checkout and its historical locks are never rewritten.
Only the explicitly selected host lock in a new, disposable source directory
is replaced. No guest build, proof generation, or admission is performed.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

FORMAL = "formal/pon-nakamoto-v1"
V2 = "evidence/pon-w1-full-v2-20261105"
OLD = "evidence/pon-w1-complete-succinct-20261028/full-proof"
MAX_FILES = 20_000
MAX_FILE = 64 * 1024 * 1024
MAX_TOTAL = 256 * 1024 * 1024
HEX40 = re.compile(r"[0-9a-f]{40}\Z")


@dataclass(frozen=True)
class Profile:
    directory: str
    alternate: str
    original_blob: str
    alternate_blob: str
    alternate_sha256: str
    paths: tuple[str, ...]


# Cargo fmt --all follows the workspace Node test's cross-root #[path].
COMMON = ("trillionnium", "config/pon/work-profile-v1.json", "rust-toolchain.toml",
          "tests/fuzz/fuzz_targets/support/work_certificate.rs")
PROFILES = {
    "native-cost": Profile(
        f"{FORMAL}/w1_native_cost", "Cargo.current-host.lock",
        "97b3158d54c2984522ad623713d3c85bcdc9b04b",
        "054753f10b1f1547d6cb40d8c175e949bcd79bd9",
        "877d8d133c427c8c5103dee5c403ee78ee03d05ce2bb3a57eeaee4061876584d",
        COMMON + (f"{FORMAL}/w1_native_cost", f"{FORMAL}/w1_zkvm/relation",
                  f"{FORMAL}/w1_zkvm/host/src/bin/w1-native-cost.rs")),
    "v2-verifier": Profile(
        f"{FORMAL}/w1_v2_verifier", "Cargo.current-host.lock",
        "7cdfb0225d37ec8140fb6672a57851854371030c",
        "852092ffa28e0fafa3c88bde4eeb457b2af4fe3e",
        "495d522e0740c08e384ee7c6ac893c994edf64150698be917df520131109a29f",
        COMMON + (f"{FORMAL}/w1_v2_verifier", f"{FORMAL}/w1_hardened_verifier",
                  f"{FORMAL}/w1_zkvm/relation", f"{V2}/input.bin",
                  f"{V2}/header.bin", f"{V2}/expected-artifacts.bin",
                  f"{V2}/succinct.bin", f"{OLD}/input.bin", f"{OLD}/succinct.bin")),
    "retained-host-v2": Profile(
        f"{FORMAL}/w1_zkvm", "Cargo.current-retained-host.lock",
        "9cb18cf7dec99a1ae25900261129784a0d2b0424",
        "4a5c274eabdf22ff67b12e316ce6d23f0f863076",
        "ae63ffe283d6edd6fe3210b249ca8cb8b40ccf3a7a25d41bdde6267259675529",
        COMMON + (f"{FORMAL}/w1_zkvm", f"{V2}/guest.bin")),
}


class StageError(ValueError):
    pass


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise StageError(reason)


def git_blob(raw: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw,
                        usedforsecurity=False).hexdigest()


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(root), *args], env=git_env())


def git_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
               GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    return env


def path_valid(path: str) -> bool:
    return bool(path) and "\\" not in path and "\0" not in path and all(
        part not in ("", ".", "..", ".git") for part in path.split("/"))


def exact_path(path: Path, *, must_exist: bool) -> Path:
    path = path.absolute()
    require(path.resolve(strict=must_exist) == path, f"aliased path: {path}")
    return path


def source_entries(root: Path, head: str, profile: Profile) -> tuple[str, dict[str, tuple[str, int]]]:
    root = exact_path(root, must_exist=True)
    require(HEX40.fullmatch(head) is not None, "full source commit required")
    require(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root),
            "repository root differs")
    require(git(root, "rev-parse", "HEAD").decode().strip() == head,
            "source HEAD differs")
    tree = git(root, "rev-parse", head + "^{tree}").decode().strip()
    require(HEX40.fullmatch(tree) is not None, "invalid tree identity")
    entries: dict[str, tuple[str, int]] = {}
    for row in git(root, "ls-tree", "-r", "-z", "--full-tree", head, "--", *profile.paths).split(b"\0"):
        if not row:
            continue
        meta, raw_name = row.split(b"\t", 1)
        mode, kind, oid = meta.decode("ascii").split()
        name = raw_name.decode("utf-8")
        require(path_valid(name) and name not in entries, "unsafe or duplicate source path")
        require(kind == "blob" and mode in ("100644", "100755") and HEX40.fullmatch(oid) is not None,
                "only ordinary committed files may be staged")
        require(any(name == path or name.startswith(path + "/") for path in profile.paths),
                "unselected source path")
        entries[name] = (oid, int(mode[-3:], 8))
    require(0 < len(entries) <= MAX_FILES, "source file count bound")
    for selected in profile.paths:
        require(any(name == selected or name.startswith(selected + "/") for name in entries),
                f"selected source missing: {selected}")
    original = f"{profile.directory}/Cargo.lock"
    alternate = f"{profile.directory}/{profile.alternate}"
    require(entries.get(original) == (profile.original_blob, 0o644),
            "historical host lock identity differs")
    require(entries.get(alternate) == (profile.alternate_blob, 0o644),
            "current host lock identity differs")
    return tree, entries


def checked_read(path: Path) -> bytes:
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= MAX_FILE,
            f"nonordinary or oversized staged file: {path}")
    identity = lambda row: (row.st_dev, row.st_ino, row.st_mode, row.st_nlink,
                            row.st_size, row.st_mtime_ns, row.st_ctime_ns)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as stream:
        require(identity(os.fstat(stream.fileno())) == identity(info),
                f"staged file changed before read: {path}")
        raw = stream.read(MAX_FILE + 1)
        seen = os.fstat(stream.fileno())
    require(len(raw) == info.st_size and identity(seen) == identity(info)
            and identity(path.lstat()) == identity(info), f"staged file changed during read: {path}")
    return raw


def inspect_destination(destination: Path, profile: Profile, entries: dict[str, tuple[str, int]]) -> list[dict]:
    expected = set(entries)
    found = set()
    directories = {"/".join(name.split("/")[:i])
                   for name in entries for i in range(1, len(name.split("/")))}
    for parent, dirs, files in os.walk(destination, followlinks=False):
        for dirname in dirs:
            candidate = Path(parent) / dirname
            relative = candidate.relative_to(destination).as_posix()
            require(relative in directories and stat.S_ISDIR(candidate.lstat().st_mode),
                    f"unselected or aliased staged directory: {relative}")
        for filename in files:
            relative = (Path(parent) / filename).relative_to(destination).as_posix()
            require(relative in expected and relative not in found, f"unselected staged file: {relative}")
            found.add(relative)
    require(found == expected, "selected staged files missing")
    original = f"{profile.directory}/Cargo.lock"
    alternate = f"{profile.directory}/{profile.alternate}"
    result, total = [], 0
    for name, (oid, mode) in sorted(entries.items()):
        path = destination / name
        raw = checked_read(path)
        total += len(raw)
        require(total <= MAX_TOTAL, "total source byte bound")
        effective = profile.alternate_blob if name == original else oid
        require(git_blob(raw) == effective and stat.S_IMODE(path.lstat().st_mode) == mode,
                f"staged source bytes or mode differ: {name}")
        if name in (original, alternate):
            require(hashlib.sha256(raw).hexdigest() == profile.alternate_sha256,
                    "selected lock SHA-256 differs")
        result.append({"path": name, "original_git_blob": oid, "effective_git_blob": effective,
                       "mode": f"{mode:04o}", "bytes": len(raw), "effective_sha256": hashlib.sha256(raw).hexdigest()})
    return result


def extract_source(root: Path, destination: Path, entries: dict[str, tuple[str, int]]) -> None:
    # Explicit blob reads, not git archive: archive can traverse attributes
    # and lazily open unrelated tree objects, even for a path-restricted
    # partial checkout. The committed tree listing alone selects these files.
    total = 0
    with subprocess.Popen(["git", "-C", str(root), "cat-file", "--batch"],
                          env=git_env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        assert process.stdin is not None and process.stdout is not None
        try:
            for name, (oid, mode) in sorted(entries.items()):
                process.stdin.write((oid + "\n").encode("ascii"))
                process.stdin.flush()
                header = process.stdout.readline(256).decode("ascii").split()
                require(len(header) == 3 and header[:2] == [oid, "blob"]
                        and header[2].isdigit(), f"selected committed blob unavailable: {oid}")
                size = int(header[2])
                total += size
                require(0 <= size <= MAX_FILE and total <= MAX_TOTAL, "source byte bound")
                raw = process.stdout.read(size)
                require(len(raw) == size and process.stdout.read(1) == b"\n"
                        and git_blob(raw) == oid, "selected committed blob bytes differ")
                target = destination / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as output:
                    output.write(raw)
                target.chmod(mode)
            process.stdin.close()
            require(process.wait() == 0, "incomplete exact source blob selection")
        except BaseException:
            process.kill()
            process.wait()
            raise


def stage(root: Path, head: str, destination: Path, profile_name: str, profile: Profile,
          *, verify_only: bool = False) -> dict:
    root = exact_path(root, must_exist=True)
    destination = exact_path(destination, must_exist=verify_only)
    require(not destination.is_relative_to(root) and not root.is_relative_to(destination),
            "staged source must be isolated from the retained repository")
    tree, entries = source_entries(root, head, profile)
    if not verify_only:
        destination.parent.resolve(strict=True)
        destination.mkdir(mode=0o700)  # create-only, no overwrite/reuse
        extract_source(root, destination, entries)
        original = destination / profile.directory / "Cargo.lock"
        alternate = destination / profile.directory / profile.alternate
        selected = checked_read(alternate)
        require(hashlib.sha256(selected).hexdigest() == profile.alternate_sha256,
                "selected host lock SHA-256 differs")
        original.unlink()
        with original.open("xb") as stream:
            stream.write(selected)
        original.chmod(0o644)
    require(stat.S_ISDIR(destination.lstat().st_mode), "staged source root must be an ordinary directory")
    rows = inspect_destination(destination, profile, entries)
    after_tree, after_entries = source_entries(root, head, profile)
    require(after_tree == tree and after_entries == entries, "retained source identity changed")
    return {"schema": "trnm-w1-current-host-source-v1", "profile": profile_name,
            "source_commit": head, "source_tree": tree, "files": rows,
            "original_host_lock_git_blob": profile.original_blob,
            "selected_host_lock_git_blob": profile.alternate_blob,
            "selected_host_lock_sha256": profile.alternate_sha256,
            "staging_compiles_guest": False, "staging_generates_proof": False,
            "consensus_admission": False, "production_qualification": False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--profile", choices=sorted(PROFILES), required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    receipt = exact_path(args.receipt, must_exist=False)
    root = exact_path(args.repo, must_exist=True)
    destination = exact_path(args.destination, must_exist=args.verify)
    require(not receipt.is_relative_to(root) and not receipt.is_relative_to(destination),
            "receipt must be outside retained and staged sources")
    require(not os.path.lexists(receipt), "refusing existing receipt")
    result = stage(root, args.expected_head, destination, args.profile, PROFILES[args.profile],
                   verify_only=args.verify)
    with receipt.open("x", encoding="utf-8") as output:
        json.dump(result, output, sort_keys=True, indent=2)
        output.write("\n")
    print(f"verified {args.profile} source {result['source_commit']} tree {result['source_tree']}; "
          f"{len(result['files'])} files, selected lock {result['selected_host_lock_git_blob']}")


if __name__ == "__main__":
    main()
