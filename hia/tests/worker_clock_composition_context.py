"""Run the nine original clock-composition controls in their published context.

This adapter does not qualify the current Worker. It binds the complete source
snapshot from the published eighth composition, then runs one original test per
child process. The current ninth composition has its own verifier and controls.
"""
from __future__ import annotations

import ast
from hashlib import sha1, sha256
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = Path("hia/qualification/worker-clock-state-composition-20261219")
EVIDENCE_COMMIT = "ff420320b9eff08d343a00f651722eb3c4fc9b57"
SOURCE_COMMIT = "674ad3bda9a25a7331a5ba5ad1074cbcfcb9c1a1"
SOURCE_COUNT = 577
ARTIFACTS = {
    "report.json": {"bytes": 33692, "sha256":
        "8a873ecfbc7891f4b64146a190a0b1e2466c4c5e44fe06fcbb251d2e8ebf259d"},
    "members.json": {"bytes": 465122, "sha256":
        "897f4773dab7155bc3de57011ae415029578a36a37afa4a8948db583462df772"},
    "evidence.tar.xz": {"bytes": 15741708, "sha256":
        "d4075d96457101a502ed71ec9927105ffbb782fafa1ae1e896df8510058b6c43"},
}
ORIGINAL_TEST = "hia/tests/test_worker_clock_composition.py"
ORIGINAL_TEST_IDENTITY = {"bytes": 12202, "sha256":
    "da13fcf9b2074c5d9c69a7bfe08d4b04880a412d40fcb2bfe4de5308d63505bf"}
ORIGINAL_VERIFIER = "hia/platform/worker_decisions/qualify_clock_composition.py"
ORIGINAL_VERIFIER_IDENTITY = {"bytes": 36878, "sha256":
    "779204c5b88c1515548dab2ef5bca9eced2d86d32693bea976a4c708b5532a68"}
CASES = {
    "WorkerClockCompositionSources": (
        "test_retained_fifth_roster_verifier_and_cli_sources_are_unchanged",
        "test_reference_structure_retains_the_complete_fifth_roster",
        "test_reference_refuses_partial_failed_filtered_or_inconsistent_execution",
        "test_reference_clock_roster_requires_every_input_and_exact_single_acquisition",
        "test_composed_clock_must_equal_both_formal_profiles_for_all_fifty_two_inputs",
    ),
    "WorkerClockCompositionCargoEvents": (
        "test_exact_three_archives_and_cfgs_are_required_in_actual_package_events",
        "test_decisions_refuses_legacy_or_another_identity_link_name",
        "test_clock_cannot_be_omitted_from_the_declared_archive_set",
        "test_staged_archive_bytes_and_private_output_path_are_bound",
    ),
}
CASE_IDS = tuple("hia.tests.test_worker_clock_composition." + cls + "." + name
                 for cls, names in CASES.items() for name in names)
_context = None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def read_regular(path):
    path = Path(path)
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(p.is_symlink() for p in (path, *path.parents)),
            "Retained composition input is missing or aliased: " + str(path))
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "Retained composition input changed while reading")
    return raw


def canonical_name(name):
    require(type(name) is str and bool(name), "Retained composition member path is not canonical")
    path = PurePosixPath(name)
    require(not path.is_absolute() and ".." not in path.parts and str(path) == name,
            "Retained composition member path is not canonical")
    return path


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def package_inputs(root=ROOT):
    raw = {name: read_regular(Path(root) / PACKAGE / name) for name in ARTIFACTS}
    require({name: identity(value) for name, value in raw.items()} == ARTIFACTS,
            "Published eighth composition artifact identity differs")
    report = json.loads(raw["report.json"])
    require(report["schema"] == "trnm.worker-clock-state-composition-evidence.v1"
            and report["status"] == "PASS" and report["published_commit"] == SOURCE_COMMIT
            and report["published_source_blob_count"] == SOURCE_COUNT
            and report["full_test_count"] == 419 and report["normal_cli_processes"] == 25
            and report["clock_cases"] == 52 and report["complete_native_objects"] == 10
            and report["integrity_controls"] == 11 and report["source_unchanged"]
            and report["strict_clippy"] == report["workspace_format"] == "PASS"
            and report["members"] == ARTIFACTS["members.json"]
            and report["archive"] == ARTIFACTS["evidence.tar.xz"],
            "Published eighth composition report is incomplete")
    members = json.loads(raw["members.json"])
    require(type(members) is dict and len(members) == report["archive_members"] == 2297,
            "Published eighth composition member roster differs")
    return raw, members


def verify_sources(root, expected, *, output=None):
    root = Path(root)
    require(root.is_dir() and root.resolve() == root, "Retained source root is missing or aliased")
    observed, directories = {}, set()
    for parent, children, files in os.walk(root):
        base = Path(parent)
        directories.add(base.relative_to(root).as_posix())
        require(stat.S_IMODE(base.stat().st_mode) == 0o555,
                "Retained source directory permissions changed")
        for name in children:
            require(not (base / name).is_symlink(), "Linked retained source directory")
        for name in files:
            path = base / name
            require(stat.S_ISREG(path.lstat().st_mode), "Special retained source file")
            observed[path.relative_to(root).as_posix()] = {
                **identity(read_regular(path)), "mode": stat.S_IMODE(path.stat().st_mode)}
    parents = {"."}
    for name in expected:
        canonical_name(name)
        parents.update(parent.as_posix() for parent in PurePosixPath(name).parents)
    require(observed == expected and directories == parents,
            "Retained source snapshot changed or gained an unrecorded path")
    if output is not None:
        save(output, observed)
    return identity((json.dumps(observed, sort_keys=True, separators=(",", ":")) + "\n").encode())


def validate_case_result(identifier, stdout, stderr, returncode, timed_out=False):
    require(identifier in CASE_IDS, "Unknown retained composition test identity")
    text = stderr.decode("utf-8", "strict")
    rows = re.findall(r"^(test_[A-Za-z0-9_]+) \((hia\.tests\.[A-Za-z0-9_.]+)\) \.\.\. (.+)$",
                      text, re.MULTILINE)
    counts = re.findall(r"^Ran ([0-9]+) tests? in [0-9.]+s$", text, re.MULTILINE)
    require(returncode == 0 and not timed_out
            and rows == [(identifier.rsplit(".", 1)[1], identifier, "ok")]
            and counts == ["1"] and text.rstrip().endswith("\nOK")
            and "skipped" not in text.lower() and "unexpected success" not in text.lower(),
            "Original retained test did not execute exactly once without skipping")
    return {"id": identifier, "status": "PASS", "tests_run": 1, "skipped": 0,
            "stdout": identity(stdout), "stderr": identity(stderr), "exit_code": returncode,
            "timed_out": False, "source_commit": SOURCE_COMMIT, "evidence_commit": EVIDENCE_COMMIT,
            "current_worker_qualification_claimed": False}


class PublishedEightContext:
    def __init__(self, root=ROOT):
        self.repo = Path(root)
        self.output = Path(tempfile.mkdtemp(prefix="trnm-clock8-original-controls-")).resolve()
        self.chain = self.output / "chain"
        self.chain.mkdir()
        self.cases = []
        self.expected = {}
        raw, members = package_inputs(self.repo)
        seen, published, source_raw = [], None, {}
        with tarfile.open(fileobj=io.BytesIO(raw["evidence.tar.xz"]), mode="r:xz") as archive:
            for entry in archive:
                canonical_name(entry.name)
                require(entry.name not in seen and entry.name in members and entry.isfile()
                        and entry.uid == entry.gid == entry.mtime == 0,
                        "Published retained archive member is duplicated or special")
                expected = members[entry.name]
                require(entry.size == expected["bytes"] and entry.mode == expected["mode"]
                        and entry.mode in (0o644, 0o755), "Published retained member metadata differs")
                seen.append(entry.name)
                if entry.name.startswith("source/") or entry.name == "verification/independent-readback.json":
                    value = archive.extractfile(entry).read()
                    require(identity(value) == {key: expected[key] for key in ("bytes", "sha256")},
                            "Published retained member bytes differ")
                    if entry.name.startswith("source/"):
                        name = entry.name.removeprefix("source/")
                        canonical_name(name)
                        source_raw[name] = (value, entry.mode)
                    else:
                        published = json.loads(value)["published_source_blobs"]
        require(seen == list(members) and published is not None
                and len(source_raw) == len(published) == SOURCE_COUNT
                and set(source_raw) == set(published), "Retained source closure is incomplete")
        require(identity(source_raw[ORIGINAL_TEST][0]) == ORIGINAL_TEST_IDENTITY
                and identity(source_raw[ORIGINAL_VERIFIER][0]) == ORIGINAL_VERIFIER_IDENTITY,
                "The original clock composition verifier or tests changed")
        tree = ast.parse(source_raw[ORIGINAL_TEST][0])
        actual = {node.name: tuple(child.name for child in node.body
                    if isinstance(child, ast.FunctionDef) and child.name.startswith("test_"))
                  for node in tree.body if isinstance(node, ast.ClassDef)}
        require(actual == CASES, "Original two-class nine-method roster differs")
        for name, (value, mode) in source_raw.items():
            original = published[name]
            require(identity(value) == {key: original[key] for key in ("bytes", "sha256")}
                    and original["mode"] in ("100644", "100755")
                    and (int(original["mode"], 8) & 0o777) == mode
                    and sha1(b"blob " + str(len(value)).encode() + b"\0" + value,
                             usedforsecurity=False).hexdigest()
                    == original["git_blob"], "Retained source differs from its published Git blob")
            path = self.chain / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(value)
            mode &= ~0o222
            path.chmod(mode)
            self.expected[name] = {**identity(value), "mode": mode}
        for parent, _, _ in os.walk(self.chain, topdown=False):
            Path(parent).chmod(0o555)
        self.before = verify_sources(self.chain, self.expected, output=self.output / "source-before.json")
        save(self.output / "source-map.json", self.expected)
        save(self.output / "published-source-blobs.json", published)
        save(self.output / "context.json", {"schema": "trnm.worker-clock-composition-original-context.v1",
            "evidence_commit": EVIDENCE_COMMIT, "source_commit": SOURCE_COMMIT,
            "artifacts": ARTIFACTS, "source_count": SOURCE_COUNT, "source_map": self.before,
            "original_cases": CASE_IDS, "source_mode": "published mode with write bits removed",
            "current_worker_qualification_claimed": False})

    def run(self, identifier):
        require(identifier in CASE_IDS and identifier not in [row["id"] for row in self.cases],
                "Unknown or repeated retained composition case")
        require(verify_sources(self.chain, self.expected) == self.before,
                "Retained context changed before the original case")
        folder = self.output / (str(len(self.cases)).zfill(2) + "-" + identifier.rsplit(".", 1)[1])
        folder.mkdir()
        self.cases.append({"id": identifier, "status": "RUNNING"})
        env = {key: value for key, value in os.environ.items()
               if not key.startswith("PYTHON") and key not in ("LD_PRELOAD", "LD_AUDIT")
               and not (key.startswith("TRNM_") and key.endswith("_PROFILE"))}
        env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1", PYTHONIOENCODING="utf-8")
        argv = [str(Path(sys.executable).resolve()), "-B", "-m", "unittest", identifier, "-v"]
        save(folder / "command.json", {"argv": argv, "cwd": str(self.chain), "timeout_seconds": 120})
        timed_out = False
        try:
            result = subprocess.run(argv, cwd=self.chain, env=env, capture_output=True, timeout=120)
            stdout, stderr, code = result.stdout, result.stderr, result.returncode
        except subprocess.TimeoutExpired as error:
            stdout, stderr, code = error.stdout or b"", error.stderr or b"", None
            timed_out = True
        (folder / "stdout.raw").write_bytes(stdout)
        (folder / "stderr.raw").write_bytes(stderr)
        after = verify_sources(self.chain, self.expected, output=folder / "source-after-map.json")
        save(folder / "source-after.json", {"source_count": SOURCE_COUNT, "source_map": after,
                                            "unchanged": after == self.before})
        require(after == self.before, "Retained context changed during the original case")
        try:
            receipt = validate_case_result(identifier, stdout, stderr, code, timed_out)
        except Exception:
            self.cases[-1] = {"id": identifier, "status": "FAIL", "exit_code": code,
                "timed_out": timed_out, "stdout": identity(stdout), "stderr": identity(stderr)}
            save(folder / "result.json", self.cases[-1])
            raise
        receipt.update(source_count=SOURCE_COUNT, source_map=after, source_unchanged=True,
                       evidence_directory=str(folder))
        self.cases[-1] = receipt
        save(folder / "result.json", receipt)
        print(json.dumps({"retained_original_case": receipt,
            "stdout_utf8": stdout.decode("utf-8", "strict"),
            "stderr_utf8": stderr.decode("utf-8", "strict")}, sort_keys=True), flush=True)

    def finish(self):
        after = verify_sources(self.chain, self.expected, output=self.output / "source-after.json")
        package_inputs(self.repo)
        require(after == self.before and self.cases,
                "Retained context changed or no genuine original case was executed")
        passed = all(row["status"] == "PASS" for row in self.cases)
        result = {"schema": "trnm.worker-clock-composition-original-context-result.v1",
            "status": "PASS" if passed else "FAIL", "source_commit": SOURCE_COMMIT,
            "evidence_commit": EVIDENCE_COMMIT,
            "source_count": SOURCE_COUNT, "source_before": self.before, "source_after": after,
            "source_unchanged": True, "cases": self.cases, "tests_run": len(self.cases), "skipped": 0,
            "evidence_directory": str(self.output), "current_worker_qualification_claimed": False}
        save(self.output / "result.json", result)
        print(json.dumps({"retained_original_context": result}, sort_keys=True), flush=True)
        require(passed, "A retained original composition case failed")


def begin():
    global _context
    require(_context is None, "Retained composition context already active")
    _context = PublishedEightContext()


def run_retained_case(identifier):
    require(_context is not None, "Retained composition context was not initialized")
    _context.run(identifier)


def finish():
    global _context
    require(_context is not None, "Retained composition context was not initialized")
    try:
        _context.finish()
    finally:
        _context = None
