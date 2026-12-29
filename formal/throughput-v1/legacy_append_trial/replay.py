"""Rebuild a source-bound research candidate without modifying the checkout."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
NATIVE = "30663bb31803fd1fe41c4e4a07c8b8626c3c54cd"
NODE = Path("trillionnium/crates/trnm-pon-node")
INPUTS = (
    "trillionnium", "config", "formal/pon-nakamoto-v1/vectors",
    "formal/pon-nakamoto-v1/q4_reference_go", "tests/vectors", "tests/fixtures",
    "tests/fuzz", "scripts/cell_sealed_bootstrap_v1.py",
)
OUTPUTS = {
    NODE / "src/store.rs": "834d976691dbaa2cd066b5cdbc6760906f94251667ae7660949d6508c661f9e8",
    NODE / "examples/continuous_pipeline.rs": "01cae6d5bfa82a7dc483d466cb9c688846999cadcf4598f82a739a73b8227511",
    NODE / "tests/legacy_append_positive.rs": "fb749f3f60e52e50e09e958c5227a03c8b6928c3eb78587fa4181f86de18bc08",
}
EXPECTED_TESTS = (
    "borrowed_progress_bytes_match_original",
    "legacy_append_repeated_recipients_match_configured_root_and_restart",
    "legacy_append_new_recipients_match_configured_root_and_restart",
)
ROOT_TESTS = tuple("pon_executor::root_arithmetic_tests::" + name for name in (
    "arithmetic_root_ascii_encoding_matches_independent_serde_reference",
    "borrowed_non_account_partition_keeps_actual_rows_changes_and_original_roots",
    "arithmetic_root_distinguishes_exact_numeric_values_and_full_non_account_views",
))


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO)


def stage(folder):
    """Copy the selected tracked bytes, excluding any local build products."""
    head = git("rev-parse", "HEAD").decode().strip()
    if git("rev-parse", head + ":trillionnium").decode().strip() != NATIVE:
        raise ValueError("unreviewed native tree")
    files = {}
    for item in git("ls-tree", "-rz", head, "--", *INPUTS).split(b"\0"):
        if not item:
            continue
        meta, relative = item.split(b"\t", 1)
        mode, kind, oid = meta.split()
        path = Path(os.fsdecode(relative))
        data = (REPO / path).read_bytes()
        key = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest().encode()
        if (mode, kind, key) != (b"100644", b"blob", oid):
            raise ValueError(f"unexpected input {path}")
        dest = folder / path
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(data)
        files[path] = hashlib.sha256(data).hexdigest()
    patches = [str(HERE / (path.name + ".patch")) for path in OUTPUTS]
    cmd = ["git", "apply", "--no-index", "--unidiff-zero", "--whitespace=error"]
    env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(folder.parent))
    for extra in (["--check"], []):
        subprocess.run([*cmd, *extra, *patches], cwd=folder, env=env, check=True)
    actual = {p.relative_to(folder): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in folder.rglob("*") if p.is_file()}
    if actual != {**files, **OUTPUTS}:
        raise ValueError("patched bytes differ from the candidate")
    print(json.dumps(dict(head=head, native_tree=NATIVE, inputs=len(files),
                          outputs=len(actual), trial_only=True)), flush=True)


def build(folder):
    env = dict(os.environ, CARGO_TARGET_DIR=str(folder / "target"),
               CARGO_INCREMENTAL="0", CARGO_PROFILE_TEST_DEBUG="0",
               CARGO_PROFILE_DEV_DEBUG="0", CARGO_TERM_COLOR="never")
    common = ["--offline", "--locked"]
    node = ["-p", "trnm-pon-node", "--test", "legacy_append_positive",
            "--example", "continuous_pipeline"]

    def run(*args, capture=False):
        return subprocess.run(["cargo", *args], cwd=folder / "trillionnium",
                              env=env, check=True, text=True,
                              stdout=subprocess.PIPE if capture else None).stdout

    run("fmt", "--all", "--", "--check")
    graph = json.loads(run("metadata", *common, "--format-version=1", capture=True))
    if len(graph["workspace_members"]) != 26:
        raise ValueError("workspace size")
    for target, names in ((node, EXPECTED_TESTS),
                          (["-p", "trnm-mvcc-fee", "--lib"], ROOT_TESTS)):
        log = run("test", *common, *target, "--", "--exact", *names,
                  "--test-threads=1", capture=True)
        print(log, end="", flush=True)
        for name in names:
            if log.splitlines().count(f"test {name} ... ok") != 1:
                raise ValueError(f"expected exactly one test result for {name}")
    run("clippy", *common, *node, "--lib", "--no-deps", "--", "-D", "warnings")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="also run offline Cargo checks")
    opts = parser.parse_args()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=REPO, check=True)
    with tempfile.TemporaryDirectory(prefix="legacy-append-trial-") as tmp:
        trial = Path(tmp).resolve()
        stage(trial)
        if opts.build:
            build(trial)
