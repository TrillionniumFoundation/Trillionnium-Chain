"""Execute byte-preserved sixth-parent guards in an explicit historical scope.

Active seven is verified and inverted before making the private historical
fixture. Only that suite's three extraction imports and default source paths use
its private parent. ExitStack restores them on every exit before current tests.
"""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

from hia.tests import worker_audit_original as current

CAPSULE_BYTES = 19822
CAPSULE_SHA256 = "6f366ea29847a050f525bd7622a8ff3113bec3389da358301b6b4f4619606176"
HISTORICAL_TEST_BYTES = 40432
HISTORICAL_TEST_SHA256 = "f023a04b0635226230555c318e3376c1e4ffcbdf96a2947429461db1636b14ee"
HISTORICAL_TEST_COUNT = 29
CAPSULE = Path(__file__).with_name("worker_audit_sixth_parent_original.py")
TESTS = Path(__file__).with_name("test_worker_audit_original.py")
HISTORICAL_MODULE_NAME = "hia.tests.verified_sixth_parent_audit_guards"
SIBLINGS = {
    "main.rs": (78851, "047fa77a03660bd33310ccff706a49ded4ad7c66d30d98cd620cecd0e538f27c"),
    "dispatch.rs": (2573, "635fa3245e6efda081ecca44a899f66550c778455ad8fceabad478cc9d018f23"),
}
HISTORY_LOAD_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 29 historical guards on the verified sixth parent.\"\"\"\n    from hia.tests.worker_audit_verified_sixth_parent import verified_sixth_suite\n    return verified_sixth_suite(loader, Path(__file__))\n\n"


def read_regular(path):
    path = Path(path)
    current.require(path.is_file() and path.stat().st_nlink == 1
                    and not any(item.is_symlink() for item in (path, *path.parents)),
                    "Historical audit fixture source is missing or aliased")
    return path.read_bytes()


def historical_sources(tests_path=TESTS):
    capsule = read_regular(CAPSULE)
    current.require(current.exact(capsule, CAPSULE_BYTES, CAPSULE_SHA256),
                    "Historical sixth reader capsule changed")
    live_tests = read_regular(tests_path)
    current.require(live_tests.count(HISTORY_LOAD_HOOK) == 1,
                    "Historical audit load hook differs")
    tests = live_tests.replace(HISTORY_LOAD_HOOK, b"", 1)
    current.require(current.exact(tests, HISTORICAL_TEST_BYTES, HISTORICAL_TEST_SHA256),
                    "Historical 29 audit test bodies changed")
    return capsule, tests, live_tests


def test_roster(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from test_roster(item)
        else:
            yield item.id()


class VerifiedSixthParentSuite(unittest.TestSuite):
    def __init__(self, suite, temporary, root, tests_path, live_tests, parent, siblings,
                 historical, context):
        super().__init__(suite)
        self.temporary = temporary
        self.live_root = root
        self.tests_path = tests_path
        self.live_tests = live_tests
        self.parent = parent
        self.siblings = siblings
        self.historical = historical
        self.qualification_context = context

    def close(self):
        if self.temporary is not None:
            self.temporary.cleanup()
            self.temporary = None

    def verify_live(self):
        active = read_regular(self.live_root / current.AUDIT)
        current.require(current.recover_index_parent(active) == self.parent,
                        "Active seventh source changed around historical guard execution")
        capsule, _, tests = historical_sources(self.tests_path)
        current.require(tests == self.live_tests, "Historical audit test source changed during execution")
        worker = (self.live_root / current.AUDIT).parent
        for name, raw in self.siblings.items():
            current.require(read_regular(worker / name) == raw,
                            "Historical guard caller source changed during execution")
        return capsule

    def run(self, result, debug=False):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        modules = (scope, cells, preselection)
        historical_audit = self.historical.ROOT / self.historical.AUDIT
        bindings = [
            *((module, "read_original_audit", self.historical.read_original_audit) for module in modules),
            (scope, "WORKER", historical_audit.parent),
            (cells, "ACTIVE_RUST", historical_audit),
            (preselection, "ORIGINAL_AUDIT", historical_audit),
        ]
        originals = [(module, name, getattr(module, name)) for module, name, _ in bindings]
        try:
            self.verify_live()
            with ExitStack() as contexts:
                for module, name, value in bindings:
                    contexts.enter_context(patch.object(module, name, value))
                observed = super().run(result, debug)
                current.require(read_regular(self.historical.ROOT / self.historical.AUDIT) == self.parent,
                                "Verified sixth historical fixture changed during its guard suite")
            self.verify_live()
            return observed
        finally:
            restored = all(getattr(module, name) is original
                           for module, name, original in originals)
            self.qualification_context["extractor_contexts_restored"] = restored
            self.close()
            if not restored:
                raise AssertionError("Historical extractor context leaked outside its suite")


def verified_sixth_suite(loader, tests_path=TESTS, *, root=None):
    root = current.ROOT if root is None else Path(root)
    binding = current.original_audit_binding(root)
    current.require(binding.get("index_projection_applied") is True
                    and binding["active_file_bytes"] == current.INDEX_ACTIVE_BYTES
                    and binding["active_file_sha256"] == current.INDEX_ACTIVE_SHA256,
                    "Historical suite did not originate from active seventh projection")
    active = read_regular(root / current.AUDIT)
    parent = current.recover_index_parent(active)
    capsule, tests, live_tests = historical_sources(tests_path)
    worker = (root / current.AUDIT).parent
    siblings = {name: read_regular(worker / name) for name in SIBLINGS}
    for name, raw in siblings.items():
        current.require(current.exact(raw, *SIBLINGS[name]),
                        "Historical sixth caller fixture identity differs")
    temporary = tempfile.TemporaryDirectory(prefix="trnm-audit-verified-sixth-")
    try:
        fixture = Path(temporary.name)
        audit = fixture / current.AUDIT
        audit.parent.mkdir(parents=True)
        audit.write_bytes(parent)
        for name, raw in siblings.items():
            (audit.parent / name).write_bytes(raw)
        capsule_path = fixture / "hia/tests/worker_audit_sixth_parent_original.py"
        capsule_path.parent.mkdir(parents=True)
        capsule_path.write_bytes(capsule)
        historical = types.ModuleType("hia.tests.verified_sixth_parent_original")
        historical.__file__ = str(capsule_path)
        exec(compile(capsule, str(capsule_path), "exec"), historical.__dict__)
        current.require(historical.ROOT == fixture and historical.read_original_audit()
                        == current.recover_original_audit(active),
                        "Historical reader did not recover the same original audit")
        module = types.ModuleType(HISTORICAL_MODULE_NAME)
        module.__file__ = str(Path(tests_path))
        exec(compile(tests, str(tests_path), "exec"), module.__dict__)
        module.reference = historical
        suite = loader.loadTestsFromModule(module)
        roster = list(test_roster(suite))
        current.require(len(roster) == HISTORICAL_TEST_COUNT
                        and all(name.startswith(HISTORICAL_MODULE_NAME + ".") for name in roster),
                        "Historical audit guard roster differs")
        context = {
            "scope": "verified_sixth_parent_only",
            "current_active_file_bytes": len(active),
            "current_active_file_sha256": sha256(active).hexdigest(),
            "fixture_file_bytes": len(parent),
            "fixture_file_sha256": sha256(parent).hexdigest(),
            "reader_capsule_bytes": len(capsule),
            "reader_capsule_sha256": sha256(capsule).hexdigest(),
            "original_test_bytes": len(tests),
            "original_test_sha256": sha256(tests).hexdigest(),
            "tests": roster,
            "extractor_contexts_restored": None,
        }
        return VerifiedSixthParentSuite(suite, temporary, root, Path(tests_path), live_tests,
                                         parent, siblings, historical, context)
    except BaseException:
        temporary.cleanup()
        raise
