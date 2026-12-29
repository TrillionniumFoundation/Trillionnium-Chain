"""Run the typed Storage V2 lookup candidate on a verified temporary source tree."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
TREE = "30663bb31803fd1fe41c4e4a07c8b8626c3c54cd"
CRATE = Path("trillionnium/crates/trnm-data-availability")
INPUTS = (
    "trillionnium", "config", "formal/pon-nakamoto-v1/vectors",
    "formal/pon-nakamoto-v1/q4_reference_go", "tests/vectors", "tests/fixtures",
    "tests/fuzz", "scripts/cell_sealed_bootstrap_v1.py",
)
PATCHES = (HERE / "storage_lookup.patch", HERE / "cell_bep52_storage_lookup.rs.patch")
EXPECTED = {
    CRATE / "src/cell.rs":
        "0629b8b35850a7d8ee2b5ec34bec1afb47a7deaf36811a6b2510c1556e9209cc",
    CRATE / "src/cell/bep52_peer.rs":
        "e0c87701602b2e716ff403a6787e7747430af9f5183d8fffb29053533d07010b",
    CRATE / "src/cell/bep52_peer/dht.rs":
        "7e38492a31cd569bf9bf46c5c2747f1d8f5cc65b0bd1290c67678fa0c29283d5",
    CRATE / "src/cell/bep52_peer/dht/lookup.rs":
        "29745d84c464dd70a5f8552ff181d1e85d4971ad22a6414330251f101ad56cf7",
    CRATE / "tests/cell_bep52_storage_lookup.rs":
        "01b2f58f9876d098198b927be03e330454e0de92112bdccd6ed70872b4ae55d2",
}
TESTS = (
    "lookup_storage_topic_and_fetch_in_one_session",
    "cell::bep52_peer::dht::lookup::tests::lookup_follows_admitted_second_hop_without_dialling_tcp_or_unlisted_nodes",
    "cell::bep52_storage::tests::same_bytes_have_same_bep52_root_across_storage_sizes_and_short_file_boundaries",
    "cell::bep52_storage::peer::tests::native_tcp_4mib_pieces_use_16k_requests_and_preserve_two_original_cache_rows",
)


def copy_sources(repo, dest):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo)

    head = git("rev-parse", "HEAD").decode().strip()
    if git("rev-parse", head + ":trillionnium").decode().strip() != TREE:
        raise ValueError("unreviewed native source tree")
    files = {}
    for entry in git("ls-tree", "-rz", head, "--", *INPUTS).split(b"\0"):
        if not entry:
            continue
        attrs, filename = entry.split(b"\t", 1)
        rel = Path(os.fsdecode(filename))
        data = (repo / rel).read_bytes()
        actual = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest().encode()
        if attrs.split() != [b"100644", b"blob", actual]:
            raise ValueError(f"source mismatch at {rel}")
        path = dest / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        files[rel] = hashlib.sha256(data).hexdigest()
    env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(dest.parent))
    cmd = ["git", "apply", "--no-index", "--unidiff-zero", "--whitespace=error"]
    for flags in (["--check"], []):
        subprocess.run([*cmd, *flags, *PATCHES], cwd=dest, env=env, check=True)
    after = {p.relative_to(dest): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in dest.rglob("*") if p.is_file()}
    if after != {**files, **EXPECTED}:
        raise ValueError("unexpected trial files or content")
    print(json.dumps(dict(head=head, native_tree=TREE, inputs=len(files), outputs=len(after),
                          patched_files=len(EXPECTED), trial_only=True)), flush=True)


def build(stage, target):
    env = dict(os.environ, CARGO_TARGET_DIR=str(target), CARGO_INCREMENTAL="0",
               CARGO_PROFILE_TEST_DEBUG="0", CARGO_PROFILE_DEV_DEBUG="0",
               CARGO_TERM_COLOR="never", TMPDIR=str(stage))

    def cargo(*args, capture=False):
        return subprocess.run(["cargo", *args], cwd=stage / "trillionnium",
                              env=env, text=True, check=True,
                              stdout=subprocess.PIPE if capture else None).stdout

    locked = ["--locked", "--offline"]
    cargo("fmt", "--all", "--", "--check")
    graph = json.loads(cargo("metadata", *locked, "--format-version=1", capture=True))
    if len(graph["workspace_members"]) != 26:
        raise ValueError("workspace member count")
    focus = ["-p", "trnm-data-availability", "--lib", "--test", "cell_bep52_storage_lookup"]
    output = cargo("test", *locked, *focus, "--", "--exact", *TESTS,
                   "--test-threads=1", capture=True)
    print(output, end="", flush=True)
    for name in TESTS:
        if output.splitlines().count(f"test {name} ... ok") != 1:
            raise ValueError(f"missing exact pass for {name}")
    cargo("clippy", *locked, *focus, "--no-deps", "--", "-D", "warnings")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="run offline Cargo checks")
    parser.add_argument("--repo", type=Path, default=HERE.parents[2], help="source checkout")
    parser.add_argument("--scratch", type=Path, help="temporary source parent")
    parser.add_argument("--build-parent", type=Path, help="temporary Cargo target parent")
    args = parser.parse_args()
    repo = args.repo.resolve()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=repo, check=True,
                   env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    with TemporaryDirectory(prefix="storage-source-", dir=args.scratch) as source:
        stage = Path(source).resolve()
        copy_sources(repo, stage)
        if args.build:
            with TemporaryDirectory(prefix="storage-target-", dir=args.build_parent) as out:
                build(stage, Path(out).resolve())


if __name__ == "__main__":
    main()
