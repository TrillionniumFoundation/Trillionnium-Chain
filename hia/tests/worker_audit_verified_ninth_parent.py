"""Execute unchanged ninth and earlier guards on explicitly verified parents.

Active ten is bound before the private ninth fixture exists. The unchanged
eighth runner preserves its unchanged seventh and sixth runners. Extractor contexts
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

CAPSULE_BYTES = 46413
CAPSULE_SHA256 = "1ddb5e8dc2cae3c8ec49bd413b79dfb111709bf6259115a1c694c7c0f0acd066"
CAPSULE = Path(__file__).with_name("worker_audit_ninth_parent_original.py")
PARENT_TESTS = {
    "original": ("test_worker_audit_original.py", 40721,
        "cab4e9a2b8c4f2599b31499f6e12f2867ed3258065178cfecab862faea4f6b96", 29),
    "index": ("test_worker_audit_index_original.py", 22242,
        "34ed217143e6ddc229e25e9cb95c850763cb004779ad0bcc5ab17ec324eb5a60", 9),
    "jsonl": ("test_worker_audit_jsonl_original.py", 25462,
        "6be514f9a0e29d5d4e2e1439b45c629f422a1c8b974a25bf9682cc77e0112268", 8),
    "provenance": ("test_worker_audit_provenance_original.py", 26937,
        "1062993ce9225595210bf2a0b729e55bf0d69647cc5afa191aa6beb4fafedac0", 9),
}
OLDER_SOURCES = {
    "worker_audit_eighth_parent_original.py": (
        34418, "283269f55016dea44d93b5257aded591a4e8e8bec4b0f6f4faebd9dfcf204c4c"),
    "worker_audit_verified_eighth_parent.py": (
        15100, "4ca7e9cb4cc2c348cb97bd0b807ca8a0530575f28ee11995edf3cca440d45d03"),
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
HISTORICAL_PROVENANCE_MODULE_NAME = "hia.tests.verified_ninth_parent_provenance_guards"
ORIGINAL_PARENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 29 original guards through the verified eighth parent.\"\"\"\n    from hia.tests.worker_audit_verified_eighth_parent import verified_eighth_suite\n    return verified_eighth_suite(loader, Path(__file__), kind=\"original\")\n\n"
ORIGINAL_CURRENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 29 original guards through the verified ninth parent.\"\"\"\n    from hia.tests.worker_audit_verified_ninth_parent import verified_ninth_suite\n    return verified_ninth_suite(loader, Path(__file__), kind=\"original\")\n\n"
INDEX_PARENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 9 index guards through the verified eighth parent.\"\"\"\n    from hia.tests.worker_audit_verified_eighth_parent import verified_eighth_suite\n    return verified_eighth_suite(loader, Path(__file__), kind=\"index\")\n\n"
INDEX_CURRENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 9 index guards through the verified ninth parent.\"\"\"\n    from hia.tests.worker_audit_verified_ninth_parent import verified_ninth_suite\n    return verified_ninth_suite(loader, Path(__file__), kind=\"index\")\n\n"
JSONL_PARENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 8 jsonl guards through the verified eighth parent.\"\"\"\n    from hia.tests.worker_audit_verified_eighth_parent import verified_eighth_suite\n    return verified_eighth_suite(loader, Path(__file__), kind=\"jsonl\")\n\n\n"
JSONL_CURRENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 8 jsonl guards through the verified ninth parent.\"\"\"\n    from hia.tests.worker_audit_verified_ninth_parent import verified_ninth_suite\n    return verified_ninth_suite(loader, Path(__file__), kind=\"jsonl\")\n\n"
PROVENANCE_PARENT_HOOK = b""
PROVENANCE_CURRENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 9 provenance guards through the verified ninth parent.\"\"\"\n    from hia.tests.worker_audit_verified_ninth_parent import verified_ninth_suite\n    return verified_ninth_suite(loader, Path(__file__), kind=\"provenance\")\n\n"
HOOKS = {
    "original": (ORIGINAL_CURRENT_HOOK, ORIGINAL_PARENT_HOOK),
    "index": (INDEX_CURRENT_HOOK, INDEX_PARENT_HOOK),
    "jsonl": (JSONL_CURRENT_HOOK, JSONL_PARENT_HOOK),
    "provenance": (PROVENANCE_CURRENT_HOOK, PROVENANCE_PARENT_HOOK),
}


def read_regular(path):
    path = Path(path)
    current.require(path.is_file() and path.stat().st_nlink == 1
                    and not any(item.is_symlink() for item in (path, *path.parents)),
                    "Historical ninth fixture source is missing or aliased")
    return path.read_bytes()


def historical_sources():
    captured = {"capsule": read_regular(CAPSULE)}
    current.require(current.exact(captured["capsule"], CAPSULE_BYTES, CAPSULE_SHA256),
                    "Historical ninth reader capsule changed")
    for name, identity in OLDER_SOURCES.items():
        raw = read_regular(Path(__file__).with_name(name))
        current.require(current.exact(raw, *identity),
                        "Historical earlier reader or runner changed: " + name)
        captured[name] = raw
    for kind, (name, length, identity, _) in PARENT_TESTS.items():
        raw = read_regular(Path(__file__).with_name(name))
        active_hook, parent_hook = HOOKS[kind]
        current.require(raw.count(active_hook) == 1,
                        "Historical ninth guard outer hook differs: " + kind)
        parent = raw.replace(active_hook, parent_hook, 1)
        current.require(current.exact(parent, length, identity),
                        "Historical ninth guard bodies changed: " + kind)
        captured[kind + "_live"] = raw
        captured[kind] = parent
    return captured


def test_roster(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from test_roster(item)
        else:
            yield item.id()


class VerifiedNinthParentSuite(unittest.TestSuite):
    def __init__(self, suite, temporary, live_root, parent, parent_lib, siblings, support,
                 historical, captured, closers, context):
        # Preserve every inner verified-eighth/seventh/sixth suite run/restore boundary.
        super().__init__([suite])
        self.temporary = temporary
        self.live_root = live_root
        self.parent = parent
        self.parent_lib = parent_lib
        self.siblings = siblings
        self.support = support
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
        current.require(binding.get("query_projection_applied") is True,
                        "Historical suite lost its active tenth binding")
        active = read_regular(self.live_root / current.AUDIT)
        current.require(current.recover_query_parent(active) == self.parent,
                        "Active tenth audit changed around historical guard execution")
        active_lib = read_regular(self.live_root / current.JSONL_LIB)
        current.require(current.recover_query_lib_parent(active_lib) == self.parent_lib,
                        "Active tenth lib changed around historical guard execution")
        current.require(historical_sources() == self.captured,
                        "Historical ninth sources changed during guard execution")
        for relative, raw in self.support.items():
            current.require(read_regular(self.live_root / relative) == raw,
                            "Historical ninth support changed during execution")
        worker = (self.live_root / current.AUDIT).parent
        for name, raw in self.siblings.items():
            current.require(read_regular(worker / name) == raw,
                            "Historical ninth caller identity changed")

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
                                "Verified ninth fixture changed during guard execution")
                current.require(read_regular(self.historical.ROOT / current.JSONL_LIB)
                                == self.parent_lib,
                                "Verified ninth lib fixture changed during guard execution")
            for relative, raw in self.support.items():
                current.require(read_regular(self.historical.ROOT / relative) == raw,
                                "Historical ninth support fixture changed")
            self.verify_live()
            return observed
        finally:
            restored = all(getattr(module, name) is original
                           for module, name, original in originals)
            self.qualification_context["extractor_contexts_restored"] = restored
            self.close()
            if not restored:
                raise AssertionError("Historical ninth extractor context leaked")


def verified_ninth_suite(loader, tests_path=None, *, kind, root=None):
    current.require(kind in PARENT_TESTS, "Unknown historical ninth guard scope")
    root = current.ROOT if root is None else Path(root)
    binding = current.original_audit_binding(root)
    current.require(binding.get("query_projection_applied") is True
                    and binding["active_file_bytes"] == current.QUERY_ACTIVE_BYTES
                    and binding["active_file_sha256"] == current.QUERY_ACTIVE_SHA256,
                    "Historical suite did not originate from active tenth projection")
    active = read_regular(root / current.AUDIT)
    parent = current.recover_query_parent(active)
    parent_lib = current.recover_query_lib_parent(read_regular(root / current.JSONL_LIB))
    captured = historical_sources()
    selected_name, _, _, wanted_count = PARENT_TESTS[kind]
    selected_path = Path(__file__).with_name(selected_name)
    tests_path = selected_path if tests_path is None else Path(tests_path)
    current.require(read_regular(tests_path) == captured[kind + "_live"],
                    "Historical ninth guard invocation source differs")
    worker = (root / current.AUDIT).parent
    siblings = {name: read_regular(worker / name) for name in SIBLINGS}
    for name, raw in siblings.items():
        current.require(current.exact(raw, *SIBLINGS[name]),
                        "Historical ninth caller fixture identity differs")
    support = {
        relative: current.read_provenance_source(root, relative, length, identity, "historical support")
        for relative, length, identity in (
            (current.PROVENANCE_BOUNDARY, current.PROVENANCE_BOUNDARY_BYTES,
             current.PROVENANCE_BOUNDARY_SHA256),
            (current.PROVENANCE_NATIVE, current.PROVENANCE_NATIVE_BYTES,
             current.PROVENANCE_NATIVE_SHA256),
        )
    }
    temporary = tempfile.TemporaryDirectory(prefix="trnm-audit-verified-ninth-")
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
        for relative, raw in support.items():
            path = fixture / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        tests_directory = fixture / "hia/tests"
        tests_directory.mkdir(parents=True)
        private = {"worker_audit_original.py": captured["capsule"]}
        private.update({name: captured[name] for name in OLDER_SOURCES})
        private.update({value[0]: captured[name] for name, value in PARENT_TESTS.items()})
        for name, raw in private.items():
            (tests_directory / name).write_bytes(raw)
        capsule_path = tests_directory / "worker_audit_original.py"
        historical = types.ModuleType("hia.tests.verified_ninth_parent_original")
        historical.__file__ = str(capsule_path)
        exec(compile(captured["capsule"], str(capsule_path), "exec"), historical.__dict__)
        current.require(historical.ROOT == fixture
                        and historical.original_audit_binding()["active_file_sha256"]
                        == current.QUERY_PARENT_SHA256
                        and historical.read_original_audit() == current.recover_original_audit(active),
                        "Historical ninth reader did not bind the exact recovered parent")
        eighth_path = tests_directory / "worker_audit_verified_eighth_parent.py"
        eighth = types.ModuleType("hia.tests.verified_ninth_private_eighth_runner")
        eighth.__file__ = str(eighth_path)
        exec(compile(captured["worker_audit_verified_eighth_parent.py"],
                     str(eighth_path), "exec"), eighth.__dict__)
        eighth.current = historical
        if kind in {"original", "index", "jsonl"}:
            suite = eighth.verified_eighth_suite(
                loader, tests_directory / selected_name, kind=kind, root=fixture)
            closers.append(suite.close)
            wanted_roster = suite.qualification_context["tests"]
        else:
            module = types.ModuleType(HISTORICAL_PROVENANCE_MODULE_NAME)
            module.__file__ = str(tests_directory / selected_name)
            exec(compile(captured["provenance"], module.__file__, "exec"), module.__dict__)
            module.reference = historical
            module.history = eighth
            suite = loader.loadTestsFromModule(module)
            wanted_roster = list(test_roster(suite))
            current.require(all(name.startswith(HISTORICAL_PROVENANCE_MODULE_NAME + ".")
                                for name in wanted_roster),
                            "Historical ninth provenance guard module differs")
        roster = list(test_roster(suite))
        current.require(len(roster) == wanted_count and len(set(roster)) == wanted_count
                        and roster == wanted_roster,
                        "Historical ninth guard roster differs")
        context = {
            "scope": "verified_ninth_parent_only",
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
        if kind in {"original", "index", "jsonl"}:
            context["inner_eighth_context"] = suite.qualification_context
        return VerifiedNinthParentSuite(suite, temporary, root, parent, parent_lib, siblings, support,
                                        historical, captured, closers, context)
    except BaseException:
        for close in closers:
            close()
        temporary.cleanup()
        raise
