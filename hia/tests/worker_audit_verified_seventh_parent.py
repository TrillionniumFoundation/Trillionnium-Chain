"""Execute preserved seventh guards only inside an explicit parent fixture.

Active eight and its lib are bound before the private seventh fixture exists.
The original 29 guards use their unchanged inner verified-sixth runner.
The original nine index guards bind private seven. Extractor contexts are
scoped to this suite, nest correctly, and restore on every exit.
"""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

from hia.tests import worker_audit_original as current

CAPSULE_BYTES = 27571
CAPSULE_SHA256 = "5c0b1b21ec2e5b65f7bb8d539709d72bcf20881857ffcd0dfd50f36bf19e2112"
ORIGINAL_TEST_BYTES = 40697
ORIGINAL_TEST_SHA256 = "2fbe8373e4ebd33e14533c9ef38125bc116fdbf321089ed87e8edd47d83afde4"
INDEX_TEST_BYTES = 21960
INDEX_TEST_SHA256 = "8b6c488a8f8f7d39d2f6ecef73bd23ad8a17c3d3299eb22fbdfdb116639fdc8c"
SIXTH_CAPSULE_BYTES = 19822
SIXTH_CAPSULE_SHA256 = "6f366ea29847a050f525bd7622a8ff3113bec3389da358301b6b4f4619606176"
SIXTH_RUNNER_BYTES = 8972
SIXTH_RUNNER_SHA256 = "605f3fa39961c33b98808d892d302cdb470e80700db34de7dfc6f04b97c2f741"
CAPSULE = Path(__file__).with_name("worker_audit_seventh_parent_original.py")
ORIGINAL_TESTS = Path(__file__).with_name("test_worker_audit_original.py")
INDEX_TESTS = Path(__file__).with_name("test_worker_audit_index_original.py")
SIXTH_CAPSULE = Path(__file__).with_name("worker_audit_sixth_parent_original.py")
SIXTH_RUNNER = Path(__file__).with_name("worker_audit_verified_sixth_parent.py")
HISTORICAL_INDEX_MODULE_NAME = "hia.tests.verified_seventh_parent_index_guards"
SIBLINGS = {
    "main.rs": (78851, "047fa77a03660bd33310ccff706a49ded4ad7c66d30d98cd620cecd0e538f27c"),
    "dispatch.rs": (2573, "635fa3245e6efda081ecca44a899f66550c778455ad8fceabad478cc9d018f23"),
}
SEVENTH_ORIGINAL_LOAD_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 29 historical guards on the verified sixth parent.\"\"\"\n    from hia.tests.worker_audit_verified_sixth_parent import verified_sixth_suite\n    return verified_sixth_suite(loader, Path(__file__))\n\n"
EIGHTH_ORIGINAL_LOAD_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 29 earlier guards through the verified seventh parent.\"\"\"\n    from hia.tests.worker_audit_verified_seventh_parent import verified_seventh_suite\n    return verified_seventh_suite(loader, Path(__file__), kind=\"original\")\n\n"
EIGHTH_INDEX_LOAD_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact nine index guards on the verified seventh parent.\"\"\"\n    from hia.tests.worker_audit_verified_seventh_parent import verified_seventh_suite\n    return verified_seventh_suite(loader, Path(__file__), kind=\"index\")\n\n"


def read_regular(path):
    path = Path(path)
    current.require(path.is_file() and path.stat().st_nlink == 1
                    and not any(item.is_symlink() for item in (path, *path.parents)),
                    "Historical seventh fixture source is missing or aliased")
    return path.read_bytes()


def historical_sources():
    captured = {
        "capsule": read_regular(CAPSULE),
        "original_live": read_regular(ORIGINAL_TESTS),
        "index_live": read_regular(INDEX_TESTS),
        "sixth_capsule": read_regular(SIXTH_CAPSULE),
        "sixth_runner": read_regular(SIXTH_RUNNER),
    }
    current.require(current.exact(captured["capsule"], CAPSULE_BYTES, CAPSULE_SHA256),
                    "Historical seventh reader capsule changed")
    current.require(current.exact(captured["sixth_capsule"], SIXTH_CAPSULE_BYTES,
                                  SIXTH_CAPSULE_SHA256),
                    "Historical sixth reader capsule changed")
    current.require(current.exact(captured["sixth_runner"], SIXTH_RUNNER_BYTES,
                                  SIXTH_RUNNER_SHA256),
                    "Original verified-sixth runner changed")
    current.require(captured["original_live"].count(EIGHTH_ORIGINAL_LOAD_HOOK) == 1,
                    "Historical original guard outer hook differs")
    captured["original"] = captured["original_live"].replace(
        EIGHTH_ORIGINAL_LOAD_HOOK, SEVENTH_ORIGINAL_LOAD_HOOK, 1)
    current.require(current.exact(captured["original"], ORIGINAL_TEST_BYTES,
                                  ORIGINAL_TEST_SHA256),
                    "Historical original 29 guard bodies changed")
    current.require(captured["index_live"].count(EIGHTH_INDEX_LOAD_HOOK) == 1,
                    "Historical index guard outer hook differs")
    captured["index"] = captured["index_live"].replace(EIGHTH_INDEX_LOAD_HOOK, b"", 1)
    current.require(current.exact(captured["index"], INDEX_TEST_BYTES, INDEX_TEST_SHA256),
                    "Historical nine index guard bodies changed")
    return captured


def test_roster(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from test_roster(item)
        else:
            yield item.id()


class VerifiedSeventhParentSuite(unittest.TestSuite):
    def __init__(self, suite, temporary, live_root, parent, parent_lib, siblings,
                 historical, captured, closers, context):
        # Preserve the inner verified-sixth suite's run/restore boundary.
        super().__init__([suite])
        self.temporary = temporary
        self.live_root = live_root
        self.parent = parent
        self.parent_lib = parent_lib
        self.siblings = siblings
        self.historical = historical
        self.captured = captured
        self.closers = closers
        self.qualification_context = context

    def close(self):
        try:
            for close in self.closers:
                close()
        finally:
            if self.temporary is not None:
                self.temporary.cleanup()
                self.temporary = None

    def verify_live(self):
        binding = current.original_audit_binding(self.live_root)
        current.require(binding.get("jsonl_projection_applied") is True,
                        "Historical suite lost its active eighth binding")
        active = read_regular(self.live_root / current.AUDIT)
        current.require(current.recover_jsonl_parent(active) == self.parent,
                        "Active eighth audit changed around historical guard execution")
        active_lib = read_regular(self.live_root / current.JSONL_LIB)
        current.require(current.recover_jsonl_lib_parent(active_lib) == self.parent_lib,
                        "Active eighth lib changed around historical guard execution")
        current.require(historical_sources() == self.captured,
                        "Historical seventh sources changed during guard execution")
        worker = (self.live_root / current.AUDIT).parent
        for name, raw in self.siblings.items():
            current.require(read_regular(worker / name) == raw,
                            "Historical seventh caller identity changed")

    def run(self, result, debug=False):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        modules = (scope, cells, preselection)
        audit = self.historical.ROOT / self.historical.AUDIT
        bindings = [
            *((module, "read_original_audit", self.historical.read_original_audit)
              for module in modules),
            (scope, "WORKER", audit.parent),
            (cells, "ACTIVE_RUST", audit),
            (preselection, "ORIGINAL_AUDIT", audit),
        ]
        originals = [(module, name, getattr(module, name)) for module, name, _ in bindings]
        try:
            self.verify_live()
            with ExitStack() as contexts:
                for module, name, value in bindings:
                    contexts.enter_context(patch.object(module, name, value))
                observed = super().run(result, debug)
                current.require(read_regular(audit) == self.parent,
                                "Verified seventh fixture changed during guard execution")
                current.require(read_regular(self.historical.ROOT / current.JSONL_LIB)
                                == self.parent_lib,
                                "Verified seventh lib fixture changed during guard execution")
            self.verify_live()
            return observed
        finally:
            restored = all(getattr(module, name) is original
                           for module, name, original in originals)
            self.qualification_context["extractor_contexts_restored"] = restored
            self.close()
            if not restored:
                raise AssertionError("Historical seventh extractor context leaked")


def verified_seventh_suite(loader, tests_path=None, *, kind, root=None):
    current.require(kind in {"original", "index"}, "Unknown historical seventh guard scope")
    root = current.ROOT if root is None else Path(root)
    binding = current.original_audit_binding(root)
    current.require(binding.get("jsonl_projection_applied") is True
                    and binding["active_file_bytes"] == current.JSONL_ACTIVE_BYTES
                    and binding["active_file_sha256"] == current.JSONL_ACTIVE_SHA256,
                    "Historical suite did not originate from active eighth projection")
    active = read_regular(root / current.AUDIT)
    parent = current.recover_jsonl_parent(active)
    parent_lib = current.recover_jsonl_lib_parent(read_regular(root / current.JSONL_LIB))
    captured = historical_sources()
    selected_path = ORIGINAL_TESTS if kind == "original" else INDEX_TESTS
    tests_path = selected_path if tests_path is None else Path(tests_path)
    current.require(read_regular(tests_path) == captured[kind + "_live"],
                    "Historical seventh guard invocation source differs")
    worker = (root / current.AUDIT).parent
    siblings = {name: read_regular(worker / name) for name in SIBLINGS}
    for name, raw in siblings.items():
        current.require(current.exact(raw, *SIBLINGS[name]),
                        "Historical seventh caller fixture identity differs")
    temporary = tempfile.TemporaryDirectory(prefix="trnm-audit-verified-seventh-")
    closers = []
    try:
        fixture = Path(temporary.name)
        audit = fixture / current.AUDIT
        audit.parent.mkdir(parents=True)
        audit.write_bytes(parent)
        for name, raw in siblings.items():
            (audit.parent / name).write_bytes(raw)
        lib = fixture / current.JSONL_LIB
        lib.parent.mkdir(parents=True)
        lib.write_bytes(parent_lib)
        tests_directory = fixture / "hia/tests"
        tests_directory.mkdir(parents=True)
        private = {
            "worker_audit_original.py": captured["capsule"],
            "worker_audit_sixth_parent_original.py": captured["sixth_capsule"],
            "worker_audit_verified_sixth_parent.py": captured["sixth_runner"],
            "test_worker_audit_original.py": captured["original"],
            "test_worker_audit_index_original.py": captured["index"],
        }
        for name, raw in private.items():
            (tests_directory / name).write_bytes(raw)
        capsule_path = tests_directory / "worker_audit_original.py"
        historical = types.ModuleType("hia.tests.verified_seventh_parent_original")
        historical.__file__ = str(capsule_path)
        exec(compile(captured["capsule"], str(capsule_path), "exec"), historical.__dict__)
        current.require(historical.ROOT == fixture
                        and historical.original_audit_binding()["active_file_sha256"]
                        == current.JSONL_PARENT_SHA256
                        and historical.read_original_audit() == current.recover_original_audit(active),
                        "Historical seventh reader did not bind the exact recovered parent")
        sixth_path = tests_directory / "worker_audit_verified_sixth_parent.py"
        sixth = types.ModuleType("hia.tests.verified_seventh_private_sixth_runner")
        sixth.__file__ = str(sixth_path)
        exec(compile(captured["sixth_runner"], str(sixth_path), "exec"), sixth.__dict__)
        sixth.current = historical
        if kind == "original":
            suite = sixth.verified_sixth_suite(loader, tests_directory / "test_worker_audit_original.py",
                                             root=fixture)
            closers.append(suite.close)
            want_count = 29
            wanted_prefix = sixth.HISTORICAL_MODULE_NAME + "."
        else:
            module = types.ModuleType(HISTORICAL_INDEX_MODULE_NAME)
            module.__file__ = str(tests_directory / "test_worker_audit_index_original.py")
            exec(compile(captured["index"], module.__file__, "exec"), module.__dict__)
            module.reference = historical
            module.history = sixth
            suite = loader.loadTestsFromModule(module)
            want_count = 9
            wanted_prefix = HISTORICAL_INDEX_MODULE_NAME + "."
        roster = list(test_roster(suite))
        current.require(len(roster) == want_count
                        and all(name.startswith(wanted_prefix) for name in roster),
                        "Historical seventh guard roster differs")
        context = {
            "scope": "verified_seventh_parent_only",
            "guard_kind": kind,
            "current_active_file_bytes": len(active),
            "current_active_file_sha256": sha256(active).hexdigest(),
            "fixture_file_bytes": len(parent),
            "fixture_file_sha256": sha256(parent).hexdigest(),
            "fixture_lib_bytes": len(parent_lib),
            "fixture_lib_sha256": sha256(parent_lib).hexdigest(),
            "reader_capsule_bytes": len(captured["capsule"]),
            "reader_capsule_sha256": sha256(captured["capsule"]).hexdigest(),
            "original_guard_bytes": len(captured[kind]),
            "original_guard_sha256": sha256(captured[kind]).hexdigest(),
            "tests": roster,
            "extractor_contexts_restored": None,
        }
        if kind == "original":
            context["inner_sixth_context"] = suite.qualification_context
        return VerifiedSeventhParentSuite(suite, temporary, root, parent, parent_lib, siblings,
                                           historical, captured, closers, context)
    except BaseException:
        for close in closers:
            close()
        temporary.cleanup()
        raise
