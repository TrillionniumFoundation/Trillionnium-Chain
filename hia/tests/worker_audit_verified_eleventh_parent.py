"""Run the exact 73 earlier guards only on the strictly recovered eleventh parent.

Every live invocation first binds active twelve. Private eleventh reader and test
modules retain their prior bytes and inner tenth/ninth/eighth/seventh/sixth scopes.
Six extractor attributes are patched only inside each suite run and restored
on every normal or exceptional exit. Current extractors never accept history.
"""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

from hia.tests import worker_audit_original as current

CAPSULE_BYTES = 63965
CAPSULE_SHA256 = "91ef942e4a56075fb3cfe0b32f1e7559e5154b7494b4f51735319bc87059d3a4"
CAPSULE = Path(__file__).with_name("worker_audit_eleventh_parent_original.py")
PARENT_TESTS = {
    "original": ("test_worker_audit_original.py", 40717,
        "6674b4fa2a92b290bd4c6928ead97b66d25d71945a8a5d127de894f899021f29", 29),
    "index": ("test_worker_audit_index_original.py", 22238,
        "c866d70501efcb68ad42494d5c385d2a3c4a83e5a432d5b9f3678101743eb552", 9),
    "jsonl": ("test_worker_audit_jsonl_original.py", 25457,
        "15663cd8bf2292028ab19207a61c022f8f26d149fe3f787732cbcc3c8f9fc4fb", 8),
    "provenance": ("test_worker_audit_provenance_original.py", 27225,
        "a2996feec0a998696e9eb3726da673ed96e5c54404cef80d702259816746e370", 9),
    "query": ("test_worker_audit_query_original.py", 27077,
        "97fe20dc903112a635b5b5c0e068de85b6cb20ee9593ea27da7a7960d9f7d73a", 9),
    "index_validation": ("test_worker_audit_index_validation_original.py", 30999,
        "368e9bdc49f60a722ff77738ed9ad84049ad01ea75270bb502b3785c7f2a00e5", 9),
}
OLDER_SOURCES = {
    "worker_audit_tenth_parent_original.py": (
        54735, "311b3658cd6aa0f74f8c0d2401240d4644f324bbf639c5a1d8c7d11d42bbc55e"),
    "worker_audit_verified_tenth_parent.py": (
        18676, "98844c6c739c261ba0d674c1fa4eeab115b9091a8ca77b793a63d35000f05271"),
    "worker_audit_ninth_parent_original.py": (
        46413, "1ddb5e8dc2cae3c8ec49bd413b79dfb111709bf6259115a1c694c7c0f0acd066"),
    "worker_audit_verified_ninth_parent.py": (
        17248, "282a31e6506b4d6dd7cc0a9f30d1f861ebf7f820c7f4ec0a0d69b4e0f7df9ab9"),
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
HISTORICAL_VALIDATION_MODULE_NAME = "hia.tests.verified_eleventh_parent_index_validation_guards"
ORIGINAL_PARENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 29 original guards through the verified tenth parent.\"\"\"\n    from hia.tests.worker_audit_verified_tenth_parent import verified_tenth_suite\n    return verified_tenth_suite(loader, Path(__file__), kind=\"original\")\n\n"
ORIGINAL_CURRENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 29 original guards through the verified eleventh parent.\"\"\"\n    from hia.tests.worker_audit_verified_eleventh_parent import verified_eleventh_suite\n    return verified_eleventh_suite(loader, Path(__file__), kind=\"original\")\n\n"
INDEX_PARENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 9 index guards through the verified tenth parent.\"\"\"\n    from hia.tests.worker_audit_verified_tenth_parent import verified_tenth_suite\n    return verified_tenth_suite(loader, Path(__file__), kind=\"index\")\n\n"
INDEX_CURRENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 9 index guards through the verified eleventh parent.\"\"\"\n    from hia.tests.worker_audit_verified_eleventh_parent import verified_eleventh_suite\n    return verified_eleventh_suite(loader, Path(__file__), kind=\"index\")\n\n"
JSONL_PARENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 8 jsonl guards through the verified tenth parent.\"\"\"\n    from hia.tests.worker_audit_verified_tenth_parent import verified_tenth_suite\n    return verified_tenth_suite(loader, Path(__file__), kind=\"jsonl\")\n\n"
JSONL_CURRENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 8 jsonl guards through the verified eleventh parent.\"\"\"\n    from hia.tests.worker_audit_verified_eleventh_parent import verified_eleventh_suite\n    return verified_eleventh_suite(loader, Path(__file__), kind=\"jsonl\")\n\n"
PROVENANCE_PARENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 9 provenance guards through the verified tenth parent.\"\"\"\n    from hia.tests.worker_audit_verified_tenth_parent import verified_tenth_suite\n    return verified_tenth_suite(loader, Path(__file__), kind=\"provenance\")\n\n"
PROVENANCE_CURRENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 9 provenance guards through the verified eleventh parent.\"\"\"\n    from hia.tests.worker_audit_verified_eleventh_parent import verified_eleventh_suite\n    return verified_eleventh_suite(loader, Path(__file__), kind=\"provenance\")\n\n"
QUERY_PARENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 9 query guards through the verified tenth parent.\"\"\"\n    from hia.tests.worker_audit_verified_tenth_parent import verified_tenth_suite\n    return verified_tenth_suite(loader, Path(__file__), kind=\"query\")\n\n"
QUERY_CURRENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 9 query guards through the verified eleventh parent.\"\"\"\n    from hia.tests.worker_audit_verified_eleventh_parent import verified_eleventh_suite\n    return verified_eleventh_suite(loader, Path(__file__), kind=\"query\")\n\n"
INDEX_VALIDATION_PARENT_HOOK = b""
INDEX_VALIDATION_CURRENT_HOOK = b"\n\ndef load_tests(loader, standard_tests, pattern):\n    \"\"\"Run the exact 9 index_validation guards through the verified eleventh parent.\"\"\"\n    from hia.tests.worker_audit_verified_eleventh_parent import verified_eleventh_suite\n    return verified_eleventh_suite(loader, Path(__file__), kind=\"index_validation\")\n\n"
HOOKS = {
    "original": (ORIGINAL_CURRENT_HOOK, ORIGINAL_PARENT_HOOK),
    "index": (INDEX_CURRENT_HOOK, INDEX_PARENT_HOOK),
    "jsonl": (JSONL_CURRENT_HOOK, JSONL_PARENT_HOOK),
    "provenance": (PROVENANCE_CURRENT_HOOK, PROVENANCE_PARENT_HOOK),
    "query": (QUERY_CURRENT_HOOK, QUERY_PARENT_HOOK),
    "index_validation": (INDEX_VALIDATION_CURRENT_HOOK, INDEX_VALIDATION_PARENT_HOOK),
}


def read_regular(path):
    path = Path(path)
    current.require(path.is_file() and path.stat().st_nlink == 1
                    and not any(item.is_symlink() for item in (path, *path.parents)),
                    "Historical eleventh fixture source is missing or aliased")
    return path.read_bytes()


def historical_sources():
    captured = {"capsule": read_regular(CAPSULE)}
    current.require(current.exact(captured["capsule"], CAPSULE_BYTES, CAPSULE_SHA256),
                    "Historical eleventh reader capsule changed")
    for name, identity in OLDER_SOURCES.items():
        raw = read_regular(Path(__file__).with_name(name))
        current.require(current.exact(raw, *identity),
                        "Historical earlier reader or runner changed: " + name)
        captured[name] = raw
    for kind, (name, length, identity, _) in PARENT_TESTS.items():
        raw = read_regular(Path(__file__).with_name(name))
        active_hook, parent_hook = HOOKS[kind]
        current.require(raw.count(active_hook) == 1,
                        "Historical eleventh guard outer hook differs: " + kind)
        parent = raw.replace(active_hook, parent_hook, 1)
        current.require(current.exact(parent, length, identity),
                        "Historical eleventh guard bodies changed: " + kind)
        captured[kind + "_live"] = raw
        captured[kind] = parent
    return captured


def test_roster(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from test_roster(item)
        else:
            yield item.id()


class VerifiedEleventhParentSuite(unittest.TestSuite):
    def __init__(self, suite, temporary, live_root, parent, parent_lib, siblings, support,
                 historical, captured, closers, context):
        # Preserve every inner tenth/ninth/eighth/seventh/sixth suite run/restore boundary.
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
        current.require(binding.get("lookup_projection_applied") is True,
                        "Historical suite lost its active twelfth binding")
        active = read_regular(self.live_root / current.AUDIT)
        current.require(current.recover_lookup_parent(active) == self.parent,
                        "Active twelfth audit changed around historical guard execution")
        active_lib = read_regular(self.live_root / current.JSONL_LIB)
        current.require(current.recover_lookup_lib_parent(active_lib) == self.parent_lib,
                        "Active twelfth lib changed around historical guard execution")
        current.require(historical_sources() == self.captured,
                        "Historical eleventh sources changed during guard execution")
        for relative, raw in self.support.items():
            current.require(read_regular(self.live_root / relative) == raw,
                            "Historical eleventh support changed during execution")
        worker = (self.live_root / current.AUDIT).parent
        for name, raw in self.siblings.items():
            current.require(read_regular(worker / name) == raw,
                            "Historical eleventh caller identity changed")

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
                                "Verified eleventh fixture changed during guard execution")
                current.require(read_regular(self.historical.ROOT / current.JSONL_LIB)
                                == self.parent_lib,
                                "Verified eleventh lib fixture changed during guard execution")
            for relative, raw in self.support.items():
                current.require(read_regular(self.historical.ROOT / relative) == raw,
                                "Historical eleventh support fixture changed")
            self.verify_live()
            return observed
        finally:
            restored = all(getattr(module, name) is original
                           for module, name, original in originals)
            self.qualification_context["extractor_contexts_restored"] = restored
            self.close()
            if not restored:
                raise AssertionError("Historical eleventh extractor context leaked")


def verified_eleventh_suite(loader, tests_path=None, *, kind, root=None):
    current.require(kind in PARENT_TESTS, "Unknown historical eleventh guard scope")
    root = current.ROOT if root is None else Path(root)
    binding = current.original_audit_binding(root)
    current.require(binding.get("lookup_projection_applied") is True
                    and binding["active_file_bytes"] == current.LOOKUP_ACTIVE_BYTES
                    and binding["active_file_sha256"] == current.LOOKUP_ACTIVE_SHA256,
                    "Historical suite did not originate from active twelfth projection")
    active = read_regular(root / current.AUDIT)
    parent = current.recover_lookup_parent(active)
    parent_lib = current.recover_lookup_lib_parent(read_regular(root / current.JSONL_LIB))
    captured = historical_sources()
    selected_name, _, _, wanted_count = PARENT_TESTS[kind]
    selected_path = Path(__file__).with_name(selected_name)
    tests_path = selected_path if tests_path is None else Path(tests_path)
    current.require(read_regular(tests_path) == captured[kind + "_live"],
                    "Historical eleventh guard invocation source differs")
    worker = (root / current.AUDIT).parent
    siblings = {name: read_regular(worker / name) for name in SIBLINGS}
    for name, raw in siblings.items():
        current.require(current.exact(raw, *SIBLINGS[name]),
                        "Historical eleventh caller fixture identity differs")
    support = {
        relative: current.read_lookup_source(
            root, relative, length, identity, "historical support")
        for relative, length, identity in (
            (current.PROVENANCE_BOUNDARY, current.PROVENANCE_BOUNDARY_BYTES,
             current.PROVENANCE_BOUNDARY_SHA256),
            (current.PROVENANCE_NATIVE, current.PROVENANCE_NATIVE_BYTES,
             current.PROVENANCE_NATIVE_SHA256),
            (current.QUERY_BOUNDARY, current.QUERY_BOUNDARY_BYTES,
             current.QUERY_BOUNDARY_SHA256),
            *current.QUERY_NATIVE_SOURCES,
            (current.INDEX_VALIDATION_BOUNDARY, current.INDEX_VALIDATION_BOUNDARY_BYTES,
             current.INDEX_VALIDATION_BOUNDARY_SHA256),
            (current.INDEX_VALIDATION_NATIVE, current.INDEX_VALIDATION_NATIVE_BYTES,
             current.INDEX_VALIDATION_NATIVE_SHA256),
        )
    }
    temporary = tempfile.TemporaryDirectory(prefix="trnm-audit-verified-eleventh-")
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
        historical = types.ModuleType("hia.tests.verified_eleventh_parent_original")
        historical.__file__ = str(capsule_path)
        exec(compile(captured["capsule"], str(capsule_path), "exec"), historical.__dict__)
        current.require(historical.ROOT == fixture
                        and historical.original_audit_binding()["active_file_sha256"]
                        == current.LOOKUP_PARENT_SHA256
                        and historical.read_original_audit() == current.recover_original_audit(active),
                        "Historical eleventh reader did not bind the exact recovered parent")
        tenth_path = tests_directory / "worker_audit_verified_tenth_parent.py"
        tenth = types.ModuleType("hia.tests.verified_eleventh_private_tenth_runner")
        tenth.__file__ = str(tenth_path)
        exec(compile(captured["worker_audit_verified_tenth_parent.py"],
                     str(tenth_path), "exec"), tenth.__dict__)
        tenth.current = historical
        if kind in {"original", "index", "jsonl", "provenance", "query"}:
            suite = tenth.verified_tenth_suite(
                loader, tests_directory / selected_name, kind=kind, root=fixture)
            closers.append(suite.close)
            wanted_roster = suite.qualification_context["tests"]
        else:
            module = types.ModuleType(HISTORICAL_VALIDATION_MODULE_NAME)
            module.__file__ = str(tests_directory / selected_name)
            exec(compile(captured["index_validation"], module.__file__, "exec"), module.__dict__)
            module.reference = historical
            module.history = tenth
            suite = loader.loadTestsFromModule(module)
            wanted_roster = list(test_roster(suite))
            current.require(all(name.startswith(HISTORICAL_VALIDATION_MODULE_NAME + ".")
                                for name in wanted_roster),
                            "Historical eleventh index-validation guard module differs")
        roster = list(test_roster(suite))
        current.require(len(roster) == wanted_count and len(set(roster)) == wanted_count
                        and roster == wanted_roster,
                        "Historical eleventh guard roster differs")
        context = {
            "scope": "verified_eleventh_parent_only",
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
        if kind in {"original", "index", "jsonl", "provenance", "query"}:
            context["inner_tenth_context"] = suite.qualification_context
        return VerifiedEleventhParentSuite(suite, temporary, root, parent, parent_lib, siblings, support,
                                        historical, captured, closers, context)
    except BaseException:
        for close in closers:
            close()
        temporary.cleanup()
        raise
