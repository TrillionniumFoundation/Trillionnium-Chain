"""Run the exact 91 earlier guards only on the strictly recovered thirteenth parent.

Every live invocation first binds active fourteen. Private thirteenth reader and
test modules retain their prior bytes and all inner verified parent scopes.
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

CAPSULE_BYTES = 85574
CAPSULE_SHA256 = 'd197766a90fac8cff6eac2f4508b6951510aafb5ad5ca214b27bbf16182f98f4'
CAPSULE = Path(__file__).with_name("worker_audit_thirteenth_parent_original.py")
PARENT_TESTS = {'original': ('test_worker_audit_original.py',
              40725,
              '5c969f54b899740a77c6d8e2b7c596d5b16137b1509d5acfe4b5d901460a48b3',
              29),
 'index': ('test_worker_audit_index_original.py',
           22246,
           'e8acbd5cbcb86f9690400397690b1cde9840d954bffcae61f1e9157bca1dedf7',
           9),
 'jsonl': ('test_worker_audit_jsonl_original.py',
           25465,
           'dc6e517801ee79c23d66c0c79294b829e39b3d8de00d9656a0aa5bd6b4e2d66a',
           8),
 'provenance': ('test_worker_audit_provenance_original.py',
                27233,
                'cad6cfb26d230f70dfba05a3435a8c255227fcfcb2cd4f501bc60f250a979687',
                9),
 'query': ('test_worker_audit_query_original.py',
           27085,
           'c386512b7024e8696fbc4b8bc360fac28be2a2b2e0d43d122f00509be0562dc5',
           9),
 'index_validation': ('test_worker_audit_index_validation_original.py',
                      31307,
                      '8d7b1f590ee7354890456984f4c8559b0bd8031b63e9c4bbcf68ceba7915ea55',
                      9),
 'lookup': ('test_worker_audit_lookup_original.py',
            32833,
            'fbe4e4ddfb20a893e313c7cdcee6d5713eedeef29fb0db0b3b378111537b24a6',
            9),
 'query_offsets': ('test_worker_audit_query_offsets_original.py',
                   33691,
                   '31e94a34555fe32d9888793ef36611e343e48dbb656f6cf798d0dbe1dd61c1c8',
                   9)}
OLDER_SOURCES = {'worker_audit_eleventh_parent_original.py': (63965,
                                              '91ef942e4a56075fb3cfe0b32f1e7559e5154b7494b4f51735319bc87059d3a4'),
 'worker_audit_verified_eleventh_parent.py': (20280,
                                              '1c58d0b5b6d2c7a62242d41507549e303d7077ff7ad91fb5ecb104c86ae3ef95'),
 'worker_audit_tenth_parent_original.py': (54735,
                                           '311b3658cd6aa0f74f8c0d2401240d4644f324bbf639c5a1d8c7d11d42bbc55e'),
 'worker_audit_verified_tenth_parent.py': (18676,
                                           '98844c6c739c261ba0d674c1fa4eeab115b9091a8ca77b793a63d35000f05271'),
 'worker_audit_ninth_parent_original.py': (46413,
                                           '1ddb5e8dc2cae3c8ec49bd413b79dfb111709bf6259115a1c694c7c0f0acd066'),
 'worker_audit_verified_ninth_parent.py': (17248,
                                           '282a31e6506b4d6dd7cc0a9f30d1f861ebf7f820c7f4ec0a0d69b4e0f7df9ab9'),
 'worker_audit_eighth_parent_original.py': (34418,
                                            '283269f55016dea44d93b5257aded591a4e8e8bec4b0f6f4faebd9dfcf204c4c'),
 'worker_audit_verified_eighth_parent.py': (15100,
                                            '4ca7e9cb4cc2c348cb97bd0b807ca8a0530575f28ee11995edf3cca440d45d03'),
 'worker_audit_seventh_parent_original.py': (27571,
                                             '5c0b1b21ec2e5b65f7bb8d539709d72bcf20881857ffcd0dfd50f36bf19e2112'),
 'worker_audit_verified_seventh_parent.py': (14591,
                                             'd19795ba04799cdd7c6e992c2e1b297007f1cf9d10dc2298976e7c165804f66a'),
 'worker_audit_sixth_parent_original.py': (19822,
                                           '6f366ea29847a050f525bd7622a8ff3113bec3389da358301b6b4f4619606176'),
 'worker_audit_verified_sixth_parent.py': (8972,
                                           '605f3fa39961c33b98808d892d302cdb470e80700db34de7dfc6f04b97c2f741'),
 'worker_audit_twelfth_parent_original.py': (74413,
                                             '7b6c3da69b508384ca3ce255dc8b93eb3ec94d32c273b2c84d2c5422bcea4a36'),
 'worker_audit_verified_twelfth_parent.py': (21604,
                                             'ddab7476e33a9a138ad0fba446e3453ef994a62882253e13bf52711272d57dd0')}
SIBLINGS = {
    "main.rs": (78851, "047fa77a03660bd33310ccff706a49ded4ad7c66d30d98cd620cecd0e538f27c"),
    "dispatch.rs": (2573, "635fa3245e6efda081ecca44a899f66550c778455ad8fceabad478cc9d018f23"),
}
HISTORICAL_OFFSETS_MODULE_NAME = 'hia.tests.verified_thirteenth_parent_query_offsets_guards'
HOOKS = {'original': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 29 origi'
              b'nal guards through the verified thirteenth parent."""\n    from hia.tests.worker_'
              b'audit_verified_thirteenth_parent import verified_thirteenth_suite\n    return ver'
              b'ified_thirteenth_suite(loader, Path(__file__), kind="original")\n\n',
              b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 29 origi'
              b'nal guards through the verified twelfth parent."""\n    from hia.tests.worker_aud'
              b'it_verified_twelfth_parent import verified_twelfth_suite\n    return verified_twe'
              b'lfth_suite(loader, Path(__file__), kind="original")\n\n'),
 'index': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 9 index '
           b'guards through the verified thirteenth parent."""\n    from hia.tests.worker_audit_ve'
           b'rified_thirteenth_parent import verified_thirteenth_suite\n    return verified_thirte'
           b'enth_suite(loader, Path(__file__), kind="index")\n\n',
           b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 9 index '
           b'guards through the verified twelfth parent."""\n    from hia.tests.worker_audit_verif'
           b'ied_twelfth_parent import verified_twelfth_suite\n    return verified_twelfth_suite(l'
           b'oader, Path(__file__), kind="index")\n\n'),
 'jsonl': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 8 jsonl '
           b'guards through the verified thirteenth parent."""\n    from hia.tests.worker_audit_ve'
           b'rified_thirteenth_parent import verified_thirteenth_suite\n    return verified_thirte'
           b'enth_suite(loader, Path(__file__), kind="jsonl")\n\n',
           b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 8 jsonl '
           b'guards through the verified twelfth parent."""\n    from hia.tests.worker_audit_verif'
           b'ied_twelfth_parent import verified_twelfth_suite\n    return verified_twelfth_suite(l'
           b'oader, Path(__file__), kind="jsonl")\n\n'),
 'provenance': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 9 pr'
                b'ovenance guards through the verified thirteenth parent."""\n    from hia.tests.wo'
                b'rker_audit_verified_thirteenth_parent import verified_thirteenth_suite\n    retur'
                b'n verified_thirteenth_suite(loader, Path(__file__), kind="provenance")\n\n',
                b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 9 pr'
                b'ovenance guards through the verified twelfth parent."""\n    from hia.tests.worke'
                b'r_audit_verified_twelfth_parent import verified_twelfth_suite\n    return verifie'
                b'd_twelfth_suite(loader, Path(__file__), kind="provenance")\n\n'),
 'query': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 9 query '
           b'guards through the verified thirteenth parent."""\n    from hia.tests.worker_audit_ve'
           b'rified_thirteenth_parent import verified_thirteenth_suite\n    return verified_thirte'
           b'enth_suite(loader, Path(__file__), kind="query")\n\n',
           b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 9 query '
           b'guards through the verified twelfth parent."""\n    from hia.tests.worker_audit_verif'
           b'ied_twelfth_parent import verified_twelfth_suite\n    return verified_twelfth_suite(l'
           b'oader, Path(__file__), kind="query")\n\n'),
 'index_validation': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact '
                      b'9 index_validation guards through the verified thirteenth parent."""\n   '
                      b' from hia.tests.worker_audit_verified_thirteenth_parent import verified_'
                      b'thirteenth_suite\n    return verified_thirteenth_suite(loader, Path(__fil'
                      b'e__), kind="index_validation")\n\n',
                      b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact '
                      b'9 index_validation guards through the verified twelfth parent."""\n    fr'
                      b'om hia.tests.worker_audit_verified_twelfth_parent import verified_twelft'
                      b'h_suite\n    return verified_twelfth_suite(loader, Path(__file__), kind="'
                      b'index_validation")\n\n'),
 'lookup': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 9 lookup'
            b' guards through the verified thirteenth parent."""\n    from hia.tests.worker_audit_v'
            b'erified_thirteenth_parent import verified_thirteenth_suite\n    return verified_thirt'
            b'eenth_suite(loader, Path(__file__), kind="lookup")\n\n',
            b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 9 lookup'
            b' guards through the verified twelfth parent."""\n    from hia.tests.worker_audit_veri'
            b'fied_twelfth_parent import verified_twelfth_suite\n    return verified_twelfth_suite('
            b'loader, Path(__file__), kind="lookup")\n\n'),
 'query_offsets': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact '
                   b'9 query_offsets guards through the verified thirteenth parent."""\n    from h'
                   b'ia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_'
                   b'suite\n    return verified_thirteenth_suite(loader, Path(__file__), kind="que'
                   b'ry_offsets")\n',
                   b'')}


def read_regular(path):
    path = Path(path)
    current.require(path.is_file() and path.stat().st_nlink == 1
                    and not any(item.is_symlink() for item in (path, *path.parents)),
                    "Historical thirteenth fixture source is missing or aliased")
    return path.read_bytes()


def historical_sources():
    captured = {"capsule": read_regular(CAPSULE)}
    current.require(current.exact(captured["capsule"], CAPSULE_BYTES, CAPSULE_SHA256),
                    "Historical thirteenth reader capsule changed")
    for name, identity in OLDER_SOURCES.items():
        raw = read_regular(Path(__file__).with_name(name))
        current.require(current.exact(raw, *identity),
                        "Historical earlier reader or runner changed: " + name)
        captured[name] = raw
    for kind, (name, length, identity, _) in PARENT_TESTS.items():
        raw = read_regular(Path(__file__).with_name(name))
        active_hook, parent_hook = HOOKS[kind]
        current.require(raw.count(active_hook) == 1,
                        "Historical thirteenth guard outer hook differs: " + kind)
        parent = raw.replace(active_hook, parent_hook, 1)
        current.require(current.exact(parent, length, identity),
                        "Historical thirteenth guard bodies changed: " + kind)
        captured[kind + "_live"] = raw
        captured[kind] = parent
    return captured


def test_roster(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from test_roster(item)
        else:
            yield item.id()


class VerifiedThirteenthParentSuite(unittest.TestSuite):
    def __init__(self, suite, temporary, live_root, parent, parent_lib, siblings, support,
                 historical, captured, closers, context):
        # Preserve every inner twelfth/eleventh/tenth/ninth/eighth/seventh/sixth suite boundary.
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
        current.require(binding.get("path_format_projection_applied") is True,
                        "Historical suite lost its active fourteenth binding")
        active = read_regular(self.live_root / current.AUDIT)
        current.require(current.recover_path_format_parent(active) == self.parent,
                        "Active thirteenth audit changed around historical guard execution")
        active_lib = read_regular(self.live_root / current.JSONL_LIB)
        current.require(current.recover_path_format_lib_parent(active_lib) == self.parent_lib,
                        "Active thirteenth lib changed around historical guard execution")
        current.require(historical_sources() == self.captured,
                        "Historical thirteenth sources changed during guard execution")
        for relative, raw in self.support.items():
            current.require(read_regular(self.live_root / relative) == raw,
                            "Historical thirteenth support changed during execution")
        worker = (self.live_root / current.AUDIT).parent
        for name, raw in self.siblings.items():
            current.require(read_regular(worker / name) == raw,
                            "Historical thirteenth caller identity changed")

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
                                "Verified thirteenth fixture changed during guard execution")
                current.require(read_regular(self.historical.ROOT / current.JSONL_LIB)
                                == self.parent_lib,
                                "Verified thirteenth lib fixture changed during guard execution")
            for relative, raw in self.support.items():
                current.require(read_regular(self.historical.ROOT / relative) == raw,
                                "Historical thirteenth support fixture changed")
            self.verify_live()
            return observed
        finally:
            restored = all(getattr(module, name) is original
                           for module, name, original in originals)
            self.qualification_context["extractor_contexts_restored"] = restored
            self.close()
            if not restored:
                raise AssertionError("Historical thirteenth extractor context leaked")


def verified_thirteenth_suite(loader, tests_path=None, *, kind, root=None):
    current.require(kind in PARENT_TESTS, "Unknown historical thirteenth guard scope")
    root = current.ROOT if root is None else Path(root)
    binding = current.original_audit_binding(root)
    current.require(binding.get("path_format_projection_applied") is True
                    and binding["active_file_bytes"] == current.PATH_FORMAT_ACTIVE_BYTES
                    and binding["active_file_sha256"] == current.PATH_FORMAT_ACTIVE_SHA256,
                    "Historical suite did not originate from active fourteenth projection")
    active = read_regular(root / current.AUDIT)
    parent = current.recover_path_format_parent(active)
    parent_lib = current.recover_path_format_lib_parent(read_regular(root / current.JSONL_LIB))
    captured = historical_sources()
    selected_name, _, _, wanted_count = PARENT_TESTS[kind]
    selected_path = Path(__file__).with_name(selected_name)
    tests_path = selected_path if tests_path is None else Path(tests_path)
    current.require(read_regular(tests_path) == captured[kind + "_live"],
                    "Historical thirteenth guard invocation source differs")
    worker = (root / current.AUDIT).parent
    siblings = {name: read_regular(worker / name) for name in SIBLINGS}
    for name, raw in siblings.items():
        current.require(current.exact(raw, *SIBLINGS[name]),
                        "Historical thirteenth caller fixture identity differs")
    support = {
        relative: current.read_path_format_source(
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
            (current.LOOKUP_BOUNDARY, current.LOOKUP_BOUNDARY_BYTES,
             current.LOOKUP_BOUNDARY_SHA256),
            (current.LOOKUP_NATIVE, current.LOOKUP_NATIVE_BYTES,
             current.LOOKUP_NATIVE_SHA256),
            (current.QUERY_OFFSETS_BOUNDARY, current.QUERY_OFFSETS_BOUNDARY_BYTES,
             current.QUERY_OFFSETS_BOUNDARY_SHA256),
            (current.QUERY_OFFSETS_NATIVE, current.QUERY_OFFSETS_NATIVE_BYTES,
             current.QUERY_OFFSETS_NATIVE_SHA256),
        )
    }
    temporary = tempfile.TemporaryDirectory(prefix="trnm-audit-verified-thirteenth-")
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
        historical = types.ModuleType("hia.tests.verified_thirteenth_parent_original")
        historical.__file__ = str(capsule_path)
        exec(compile(captured["capsule"], str(capsule_path), "exec"), historical.__dict__)
        current.require(historical.ROOT == fixture
                        and historical.original_audit_binding()["active_file_sha256"]
                        == current.PATH_FORMAT_PARENT_SHA256
                        and historical.read_original_audit() == current.recover_original_audit(active),
                        "Historical thirteenth reader did not bind the exact recovered parent")
        twelfth_path = tests_directory / "worker_audit_verified_twelfth_parent.py"
        twelfth = types.ModuleType("hia.tests.verified_thirteenth_private_twelfth_runner")
        twelfth.__file__ = str(twelfth_path)
        exec(compile(captured["worker_audit_verified_twelfth_parent.py"],
                     str(twelfth_path), "exec"), twelfth.__dict__)
        twelfth.current = historical
        if kind in {"original", "index", "jsonl", "provenance", "query", "index_validation", "lookup"}:
            suite = twelfth.verified_twelfth_suite(
                loader, tests_directory / selected_name, kind=kind, root=fixture)
            closers.append(suite.close)
            wanted_roster = suite.qualification_context["tests"]
        else:
            module = types.ModuleType(HISTORICAL_OFFSETS_MODULE_NAME)
            module.__file__ = str(tests_directory / selected_name)
            exec(compile(captured["query_offsets"], module.__file__, "exec"), module.__dict__)
            module.reference = historical
            module.history = twelfth
            suite = loader.loadTestsFromModule(module)
            wanted_roster = list(test_roster(suite))
            current.require(all(name.startswith(HISTORICAL_OFFSETS_MODULE_NAME + ".")
                                for name in wanted_roster),
                            "Historical thirteenth query_offsets guard module differs")
        roster = list(test_roster(suite))
        current.require(len(roster) == wanted_count and len(set(roster)) == wanted_count
                        and roster == wanted_roster,
                        "Historical thirteenth guard roster differs")
        context = {
            "scope": "verified_thirteenth_parent_only",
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
        if kind in {"original", "index", "jsonl", "provenance", "query", "index_validation", "lookup"}:
            context["inner_twelfth_context"] = suite.qualification_context
        return VerifiedThirteenthParentSuite(suite, temporary, root, parent, parent_lib, siblings, support,
                                        historical, captured, closers, context)
    except BaseException:
        for close in closers:
            close()
        temporary.cleanup()
        raise
