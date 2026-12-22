"""Execute unchanged eighth and earlier guards on explicitly verified parents.

Active nine is bound before the private eighth fixture exists. The unchanged
seventh runner preserves its unchanged inner sixth runner. Extractor contexts
remain local to each suite, nest without flattening, and restore on every exit.
"""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

from hia.tests import worker_audit_original as current

CAPSULE_BYTES = 34418
CAPSULE_SHA256 = "283269f55016dea44d93b5257aded591a4e8e8bec4b0f6f4faebd9dfcf204c4c"
CAPSULE = Path(__file__).with_name("worker_audit_eighth_parent_original.py")
PARENT_TESTS = {
    "original": ("test_worker_audit_original.py", 40724,
                 "f4a12b706f742880b5033bdaa71031cc564e3bb70c4dfe5014472bfc85b2c965", 29),
    "index": ("test_worker_audit_index_original.py", 22244,
              "0dddac37671b9213681d23f26cf2919c8107c911d62d9545b3c325a95125152a", 9),
    "jsonl": ("test_worker_audit_jsonl_original.py", 25180,
              "8c5e9a8f2e6c17b2143266df187bb543a8e61050246619b12f86de402ed3c78c", 8),
}
OLDER_SOURCES = {
    "worker_audit_seventh_parent_original.py": (
        27571, "5c0b1b21ec2e5b65f7bb8d539709d72bcf20881857ffcd0dfd50f36bf19e2112"),
    "worker_audit_verified_seventh_parent.py": (
        14591, "d19795ba04799cdd7c6e992c2e1b297007f1cf9d10dc2298976e7c165804f66a"),
    "worker_audit_sixth_parent_original.py": (
        19822, "6f366ea29847a050f525bd7622a8ff3113bec3389da358301b6b4f4619606176"),
    "worker_audit_verified_sixth_parent.py": (
        8972, "605f3fa39961c33b98808d892d302cdb470e80700db34de7dfc6f04b97c2f741"),
}
SIBLINGS = {
    "main.rs": (78851, "047fa77a03660bd33310ccff706a49ded4ad7c66d30d98cd620cecd0e538f27c"),
    "dispatch.rs": (2573, "635fa3245e6efda081ecca44a899f66550c778455ad8fceabad478cc9d018f23"),
}
HISTORICAL_JSONL_MODULE_NAME = "hia.tests.verified_eighth_parent_jsonl_guards"
ORIGINAL_PARENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 29 earlier guards through the verified seventh parent.\"\"\"\n    from hia.tests.worker_audit_verified_seventh_parent import verified_seventh_suite\n    return verified_seventh_suite(loader, Path(__file__), kind=\"original\")\n\n"
ORIGINAL_CURRENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 29 original guards through the verified eighth parent.\"\"\"\n    from hia.tests.worker_audit_verified_eighth_parent import verified_eighth_suite\n    return verified_eighth_suite(loader, Path(__file__), kind=\"original\")\n\n"
INDEX_PARENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact nine index guards on the verified seventh parent.\"\"\"\n    from hia.tests.worker_audit_verified_seventh_parent import verified_seventh_suite\n    return verified_seventh_suite(loader, Path(__file__), kind=\"index\")\n\n"
INDEX_CURRENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 9 index guards through the verified eighth parent.\"\"\"\n    from hia.tests.worker_audit_verified_eighth_parent import verified_eighth_suite\n    return verified_eighth_suite(loader, Path(__file__), kind=\"index\")\n\n"
JSONL_PARENT_HOOK = b""
JSONL_CURRENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 8 jsonl guards through the verified eighth parent.\"\"\"\n    from hia.tests.worker_audit_verified_eighth_parent import verified_eighth_suite\n    return verified_eighth_suite(loader, Path(__file__), kind=\"jsonl\")\n\n"
HOOKS = {
    "original": (ORIGINAL_CURRENT_HOOK, ORIGINAL_PARENT_HOOK),
    "index": (INDEX_CURRENT_HOOK, INDEX_PARENT_HOOK),
    "jsonl": (JSONL_CURRENT_HOOK, JSONL_PARENT_HOOK),
}


def read_regular(path):
    path = Path(path)
    current.require(path.is_file() and path.stat().st_nlink == 1
                    and not any(item.is_symlink() for item in (path, *path.parents)),
                    "Historical eighth fixture source is missing or aliased")
    return path.read_bytes()


def historical_sources():
    captured = {"capsule": read_regular(CAPSULE)}
    current.require(current.exact(captured["capsule"], CAPSULE_BYTES, CAPSULE_SHA256),
                    "Historical eighth reader capsule changed")
    for name, identity in OLDER_SOURCES.items():
        raw = read_regular(Path(__file__).with_name(name))
        current.require(current.exact(raw, *identity),
                        "Historical earlier reader or runner changed: " + name)
        captured[name] = raw
    for kind, (name, length, identity, _) in PARENT_TESTS.items():
        raw = read_regular(Path(__file__).with_name(name))
        active_hook, parent_hook = HOOKS[kind]
        current.require(raw.count(active_hook) == 1,
                        "Historical eighth guard outer hook differs: " + kind)
        parent = raw.replace(active_hook, parent_hook, 1)
        current.require(current.exact(parent, length, identity),
                        "Historical eighth guard bodies changed: " + kind)
        captured[kind + "_live"] = raw
        captured[kind] = parent
    return captured


def test_roster(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from test_roster(item)
        else:
            yield item.id()


class VerifiedEighthParentSuite(unittest.TestSuite):
    def __init__(self, suite, temporary, live_root, parent, parent_lib, siblings,
                 historical, captured, closers, context):
        # Preserve the inner verified-seventh and verified-sixth suite's run/restore boundary.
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
        current.require(binding.get("provenance_projection_applied") is True,
                        "Historical suite lost its active ninth binding")
        active = read_regular(self.live_root / current.AUDIT)
        current.require(current.recover_provenance_parent(active) == self.parent,
                        "Active ninth audit changed around historical guard execution")
        active_lib = read_regular(self.live_root / current.JSONL_LIB)
        current.require(current.recover_provenance_lib_parent(active_lib) == self.parent_lib,
                        "Active ninth lib changed around historical guard execution")
        current.require(historical_sources() == self.captured,
                        "Historical eighth sources changed during guard execution")
        worker = (self.live_root / current.AUDIT).parent
        for name, raw in self.siblings.items():
            current.require(read_regular(worker / name) == raw,
                            "Historical eighth caller identity changed")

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
                                "Verified eighth fixture changed during guard execution")
                current.require(read_regular(self.historical.ROOT / current.JSONL_LIB)
                                == self.parent_lib,
                                "Verified eighth lib fixture changed during guard execution")
            self.verify_live()
            return observed
        finally:
            restored = all(getattr(module, name) is original
                           for module, name, original in originals)
            self.qualification_context["extractor_contexts_restored"] = restored
            self.close()
            if not restored:
                raise AssertionError("Historical eighth extractor context leaked")


def verified_eighth_suite(loader, tests_path=None, *, kind, root=None):
    current.require(kind in PARENT_TESTS, "Unknown historical eighth guard scope")
    root = current.ROOT if root is None else Path(root)
    binding = current.original_audit_binding(root)
    current.require(binding.get("provenance_projection_applied") is True
                    and binding["active_file_bytes"] == current.PROVENANCE_ACTIVE_BYTES
                    and binding["active_file_sha256"] == current.PROVENANCE_ACTIVE_SHA256,
                    "Historical suite did not originate from active ninth projection")
    active = read_regular(root / current.AUDIT)
    parent = current.recover_provenance_parent(active)
    parent_lib = current.recover_provenance_lib_parent(read_regular(root / current.JSONL_LIB))
    captured = historical_sources()
    selected_name, _, _, wanted_count = PARENT_TESTS[kind]
    selected_path = Path(__file__).with_name(selected_name)
    tests_path = selected_path if tests_path is None else Path(tests_path)
    current.require(read_regular(tests_path) == captured[kind + "_live"],
                    "Historical eighth guard invocation source differs")
    worker = (root / current.AUDIT).parent
    siblings = {name: read_regular(worker / name) for name in SIBLINGS}
    for name, raw in siblings.items():
        current.require(current.exact(raw, *SIBLINGS[name]),
                        "Historical eighth caller fixture identity differs")
    temporary = tempfile.TemporaryDirectory(prefix="trnm-audit-verified-eighth-")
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
        private = {"worker_audit_original.py": captured["capsule"]}
        private.update({name: captured[name] for name in OLDER_SOURCES})
        private.update({value[0]: captured[name] for name, value in PARENT_TESTS.items()})
        for name, raw in private.items():
            (tests_directory / name).write_bytes(raw)
        capsule_path = tests_directory / "worker_audit_original.py"
        historical = types.ModuleType("hia.tests.verified_eighth_parent_original")
        historical.__file__ = str(capsule_path)
        exec(compile(captured["capsule"], str(capsule_path), "exec"), historical.__dict__)
        current.require(historical.ROOT == fixture
                        and historical.original_audit_binding()["active_file_sha256"]
                        == current.PROVENANCE_PARENT_SHA256
                        and historical.read_original_audit() == current.recover_original_audit(active),
                        "Historical eighth reader did not bind the exact recovered parent")
        seventh_path = tests_directory / "worker_audit_verified_seventh_parent.py"
        seventh = types.ModuleType("hia.tests.verified_eighth_private_seventh_runner")
        seventh.__file__ = str(seventh_path)
        exec(compile(captured["worker_audit_verified_seventh_parent.py"],
                     str(seventh_path), "exec"), seventh.__dict__)
        seventh.current = historical
        if kind in {"original", "index"}:
            suite = seventh.verified_seventh_suite(
                loader, tests_directory / selected_name, kind=kind, root=fixture)
            closers.append(suite.close)
            wanted_roster = suite.qualification_context["tests"]
        else:
            module = types.ModuleType(HISTORICAL_JSONL_MODULE_NAME)
            module.__file__ = str(tests_directory / selected_name)
            exec(compile(captured["jsonl"], module.__file__, "exec"), module.__dict__)
            module.reference = historical
            module.history = seventh
            suite = loader.loadTestsFromModule(module)
            wanted_roster = list(test_roster(suite))
            current.require(all(name.startswith(HISTORICAL_JSONL_MODULE_NAME + ".")
                                for name in wanted_roster),
                            "Historical eighth JSONL guard module differs")
        roster = list(test_roster(suite))
        current.require(len(roster) == wanted_count and len(set(roster)) == wanted_count
                        and roster == wanted_roster,
                        "Historical eighth guard roster differs")
        context = {
            "scope": "verified_eighth_parent_only",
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
        if kind in {"original", "index"}:
            context["inner_seventh_context"] = suite.qualification_context
        return VerifiedEighthParentSuite(suite, temporary, root, parent, parent_lib, siblings,
                                        historical, captured, closers, context)
    except BaseException:
        for close in closers:
            close()
        temporary.cleanup()
        raise
