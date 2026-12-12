"""Independent frozen and normal-path Worker qualification.

An optional locked local build does not enable, deploy or run a real adapter. No existing owner/pin is rewritten.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile

from hia.tests.worker_adapter_tx_receipt_probe import ROOT, compile_worker, run

FROZEN = "f913e396262fade6748c4c45823d9cef9a221d7a"
# This diagnostic rebuilds this historical archive, independently of current adapters.
RUST_TREE = "563bb7e471b3db278d50feceb3cbac7de4ab281a"
ORIGINAL_FLUSH = "c5e7051f654e5b838c41302c17fbaf56df69602d6dd6cf1d8b865f6daffd5884"
FLUSH = Path("crates/trnm-worker-agent/src/flush_submission.rs")
LEAF = Path(__file__).with_name("rust_worker_flush_verdict_shadow.rs")
GUARDS = (
    (b"if commit_idempotent_ok\n            && reveal_idempotent_ok\n            && commit_hash_observed\n            && reveal_hash_observed\n        {",
     b"WorkerFlushVerdict::Accepted => {"),
    (b"} else if commit_idempotent_ok\n            && reveal_idempotent_ok\n            && (!commit_hash_observed || !reveal_hash_observed)\n        {",
     b"}\n        WorkerFlushVerdict::MissingReceipt => {"),
    (b"} else if !commit_idempotent_ok && commit_res.terminal {",
     b"}\n        WorkerFlushVerdict::CommitRejected => {"),
    (b"} else if commit_res.terminal || reveal_res.terminal {",
     b"}\n        WorkerFlushVerdict::DeterministicRejected => {"),
    (b"} else {", b"}\n        WorkerFlushVerdict::Transient => {"),
)
OPEN = b"    Ok(\n        if commit_idempotent_ok"
NORMAL = b"""    Ok(match worker_flush_verdict(WorkerFlushEvidence([
        commit_idempotent_ok, reveal_idempotent_ok, commit_hash_observed,
        reveal_hash_observed, commit_res.terminal, reveal_res.terminal,
    ])) {
"""
CLOSE = b"        },\n    )\n}"
END = b"        }\n    })\n}"


def candidate(raw):
    if sha256(raw).hexdigest() != ORIGINAL_FLUSH:
        raise ValueError("wrong immutable original flush source")
    mark=raw.index(b"fn classify_flush_ack(")
    start=raw.index(OPEN,mark)
    stop=raw.index(b"\n#[cfg(test)]",start)
    before=raw[start:stop]
    edited=before.removeprefix(b"    Ok(\n        ")
    if not edited.endswith(CLOSE.removesuffix(b"}")+b"}\n"):
        raise ValueError("wrong original classifier end")
    for a,b in GUARDS:
        if edited.count(a)!=1:
            raise ValueError("old original classifier branch changed")
        edited=edited.replace(a,b,1)
    edited=NORMAL+edited.replace(CLOSE,END,1)
    check=edited.removeprefix(NORMAL).replace(END,CLOSE,1)
    for a,b in reversed(GUARDS):
        check=check.replace(b,a,1)
    if b"    Ok(\n        "+check != before:
        raise ValueError("ordinary Rust owner inverse differs")
    return raw[:start]+edited+raw[stop:]+b"\n"+LEAF.read_bytes()


def prepare(destination):
    if not destination.is_absolute() or destination.exists() or destination.is_symlink():
        raise ValueError("a fresh absolute scratch destination is required")
    destination_parent=destination.parent.resolve(strict=True)
    if destination_parent==ROOT or ROOT in destination_parent.parents:
        raise ValueError("refusing to use source checkout as scratch")
    tree=run(["git","-C",ROOT,"rev-parse",FROZEN+":trillionnium"]).stdout.decode().strip()
    if tree!=RUST_TREE:
        raise ValueError("frozen original workspace tree differs")
    raw=run(["git","-C",ROOT,"archive","--format=tar",tree],timeout=45).stdout
    destination.mkdir(mode=0o700)
    try:
        original=destination/"original"/"trillionnium"
        modified=destination/"candidate"/"trillionnium"
        for child in (original,modified):
            child.mkdir(parents=True)
            with tarfile.open(fileobj=BytesIO(raw),mode="r:") as archive:
                archive.extractall(child,filter="data")
        old=(original/FLUSH).read_bytes()
        if old!=(modified/FLUSH).read_bytes():
            raise ValueError("independent tree starting bytes differ")
        authored=candidate(old)
        (modified/FLUSH).write_bytes(authored)
        if (original/FLUSH).read_bytes()!=old:
            raise ValueError("original workspace was changed")
        return original,modified,sha256(old).hexdigest(),sha256(authored).hexdigest()
    except BaseException:
        # Leave only this newly-created diagnostic scratch for owner inspection.
        raise


def qualify(destination):
    old, new, old_pin, new_pin = prepare(destination)
    lock = Path("Cargo.lock")
    expected_lock = "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e"
    if any(sha256((tree / lock).read_bytes()).hexdigest() != expected_lock for tree in (old, new)):
        raise ValueError("immutable dependency locks differ")
    for_source = (old / FLUSH).read_text()
    top_tests = (old / FLUSH.with_name("tests.rs")).read_text()
    flush = re.findall(r"^    fn (classify_flush_ack_[a-z0-9_]+)\(", for_source, re.M)
    journal = re.findall(r"^fn (persisted_ack_hashes_for_task_[a-z0-9_]+)\(", top_tests, re.M)
    if (len(flush), len(journal)) != (7, 6) or len(set(flush + journal)) != 13:
        raise ValueError("fixed ordinary Worker scenario roster changed")
    ordinary = tuple(f"flush_submission::tests::{n}" for n in flush) + tuple(f"tests::{n}" for n in journal)
    shadow = "flush_submission::worker_flush_candidate_shadow_cannot_select_ack"
    env = {
        k: v for k, v in os.environ.items()
        if not k.startswith("TRNM_TEST_") and k not in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH")
    }
    for label, tree, source_pin, tests in (
        ("original", old, old_pin, ordinary),
        ("candidate", new, new_pin, (*ordinary, shadow)),
    ):
        binary = compile_worker(tree.parent)
        initial_binary = sha256(binary.read_bytes()).hexdigest()
        for name in tests:
            result = subprocess.run(
                [binary, "--exact", name, "--test-threads=1"],
                cwd=tree.parent, env=env, capture_output=True, timeout=45, check=False,
            )
            if (
                result.returncode or result.stderr or
                ("test " + name + " ... ok").encode() not in result.stdout.splitlines() or
                b"1 passed; 0 failed; 0 ignored;" not in result.stdout
            ):
                raise RuntimeError(f"{label} {name} failed: {result.stdout[-12000:]!r} {result.stderr[-2000:]!r}")
        if (
            sha256((tree / FLUSH).read_bytes()).hexdigest() != source_pin or
            sha256((tree / lock).read_bytes()).hexdigest() != expected_lock or
            sha256(binary.read_bytes()).hexdigest() != initial_binary
        ):
            raise ValueError("original/candidate inputs or binary drifted")
        print(json.dumps({
            "stage": label, "original_commit": FROZEN, "rust_tree": RUST_TREE,
            "flush_source_sha256": source_pin, "locked_dependencies_sha256": expected_lock,
            "binary_sha256": initial_binary, "passed": list(tests), "test_skipped": 0,
            "actual_hia_shadow": False, "original_owned_child": False, "production": False,
        }), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--qualify", action="store_true")
    parsed = parser.parse_args()
    if parsed.qualify:
        qualify(parsed.scratch)
    else:
        print(prepare(parsed.scratch))
