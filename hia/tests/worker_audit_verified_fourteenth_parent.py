"""Execute exact prior Worker audit guards only under a strict parent view."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from hia.tests import worker_audit_shell_projection as projection

ROOT = projection.ROOT
KINDS = {'original': ('test_worker_audit_original.py', 29), 'index': ('test_worker_audit_index_original.py', 9), 'jsonl': ('test_worker_audit_jsonl_original.py', 8), 'provenance': ('test_worker_audit_provenance_original.py', 9), 'query': ('test_worker_audit_query_original.py', 9), 'index_validation': ('test_worker_audit_index_validation_original.py', 9), 'lookup': ('test_worker_audit_lookup_original.py', 9), 'query_offsets': ('test_worker_audit_query_offsets_original.py', 9), 'path_format': ('test_worker_audit_path_format_original.py', 8), 'retry_main': ('test_worker_retry_main_original.py', 16)}
# Parent test sources remain byte-for-byte original. The old reader
# independently binds the old audit support and all nested prior scopes.
PARENT_TESTS = {'test_worker_audit_original.py': (40737, 'c670396f4d736452360b9c0f37ea0c6ceae21b3af4802f8d37561cfd6856d10e'), 'test_worker_audit_index_original.py': (22258, '219179b62bfac527354a5ad3ba3be3e97b25f36a2618950c6d271a97b151b83f'), 'test_worker_audit_jsonl_original.py': (25477, '52110b452bf680ca11dfd11eea31c2e36f9f49a0a689392a38d1ea762704546f'), 'test_worker_audit_provenance_original.py': (27245, 'c1e48e14dea3e17d7db1d472339e5d9ad48376afcd7d9183da3e5e74378309a0'), 'test_worker_audit_query_original.py': (27097, '71b94bde8a469b711ab5c05e675f82b62a173b1fff9b2d0ce2d494a3773bc382'), 'test_worker_audit_index_validation_original.py': (31319, '38a8273d2e9ccaed64fdddf4d936d54879114c00d15619c09c11a5d75d798e3a'), 'test_worker_audit_lookup_original.py': (32845, '82b0a8b028975d72cb7a4cf1bcf617478f5f71c241a7f3226b23f1fa8c00d96d'), 'test_worker_audit_query_offsets_original.py': (34004, '08215de009746cc8c6d9a12f4bdb32a3b13599b233127fca236b34c8f3d43c17'), 'test_worker_audit_path_format_original.py': (9514, 'bdcc21052e31661823134b34d3b04ffc435b2c3bfe6640ec5e2a2fb5de6a83b3'), 'test_worker_retry_main_original.py': (13091, 'f5fcf3aacc4a179642d30cedd4db0ca39374148faf508eb1b11deb52d693f1f5')}
PARENT_SUPPORT = {'hia/tests/worker_retry_main_fourteenth_parent_original.py': (13790, 'ae78cbe709f200f4952b31b56310165ce34764f59f3e1b3419087bcbcb618e10'), 'hia/tests/worker_audit_verified_thirteenth_parent.py': (24219, '9bb02ded40357360bb608c8d747109b54fe5fe62f3d60bbfcdde0f4c39d35257'), 'hia/platform/worker_decisions/static_build.py': (26752, '639f680c62f96eff241e5719cf1e0481b39292a9834454f4b3b1541f731c27ba'), 'hia/platform/worker_decisions/qualify.py': (52092, 'f35215beed6a40a4d5f231d87f61ce57608fb921cecfc2f93a20b22626ce5f5a')}

HOOKS = {'test_worker_audit_original.py': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Use the verified fourteenth parent for the exact 29 retained guards."""\n    from hia.tests.worker_audit_verified_fourteenth_parent import verified_fourteenth_suite\n    return verified_fourteenth_suite(loader, Path(__file__), kind="original")\n', b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 29 original guards through the verified thirteenth parent."""\n    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite\n    return verified_thirteenth_suite(loader, Path(__file__), kind="original")\n'), 'test_worker_audit_index_original.py': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Use the verified fourteenth parent for the exact 9 retained guards."""\n    from hia.tests.worker_audit_verified_fourteenth_parent import verified_fourteenth_suite\n    return verified_fourteenth_suite(loader, Path(__file__), kind="index")\n', b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 9 index guards through the verified thirteenth parent."""\n    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite\n    return verified_thirteenth_suite(loader, Path(__file__), kind="index")\n'), 'test_worker_audit_jsonl_original.py': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Use the verified fourteenth parent for the exact 8 retained guards."""\n    from hia.tests.worker_audit_verified_fourteenth_parent import verified_fourteenth_suite\n    return verified_fourteenth_suite(loader, Path(__file__), kind="jsonl")\n', b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 8 jsonl guards through the verified thirteenth parent."""\n    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite\n    return verified_thirteenth_suite(loader, Path(__file__), kind="jsonl")\n'), 'test_worker_audit_provenance_original.py': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Use the verified fourteenth parent for the exact 9 retained guards."""\n    from hia.tests.worker_audit_verified_fourteenth_parent import verified_fourteenth_suite\n    return verified_fourteenth_suite(loader, Path(__file__), kind="provenance")\n', b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 9 provenance guards through the verified thirteenth parent."""\n    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite\n    return verified_thirteenth_suite(loader, Path(__file__), kind="provenance")\n'), 'test_worker_audit_query_original.py': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Use the verified fourteenth parent for the exact 9 retained guards."""\n    from hia.tests.worker_audit_verified_fourteenth_parent import verified_fourteenth_suite\n    return verified_fourteenth_suite(loader, Path(__file__), kind="query")\n', b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 9 query guards through the verified thirteenth parent."""\n    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite\n    return verified_thirteenth_suite(loader, Path(__file__), kind="query")\n'), 'test_worker_audit_index_validation_original.py': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Use the verified fourteenth parent for the exact 9 retained guards."""\n    from hia.tests.worker_audit_verified_fourteenth_parent import verified_fourteenth_suite\n    return verified_fourteenth_suite(loader, Path(__file__), kind="index_validation")\n', b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 9 index_validation guards through the verified thirteenth parent."""\n    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite\n    return verified_thirteenth_suite(loader, Path(__file__), kind="index_validation")\n'), 'test_worker_audit_lookup_original.py': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Use the verified fourteenth parent for the exact 9 retained guards."""\n    from hia.tests.worker_audit_verified_fourteenth_parent import verified_fourteenth_suite\n    return verified_fourteenth_suite(loader, Path(__file__), kind="lookup")\n', b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 9 lookup guards through the verified thirteenth parent."""\n    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite\n    return verified_thirteenth_suite(loader, Path(__file__), kind="lookup")\n'), 'test_worker_audit_query_offsets_original.py': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Use the verified fourteenth parent for the exact 9 retained guards."""\n    from hia.tests.worker_audit_verified_fourteenth_parent import verified_fourteenth_suite\n    return verified_fourteenth_suite(loader, Path(__file__), kind="query_offsets")\n', b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Run the exact 9 query_offsets guards through the verified thirteenth parent."""\n    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite\n    return verified_thirteenth_suite(loader, Path(__file__), kind="query_offsets")\n'), 'test_worker_audit_path_format_original.py': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Use the verified fourteenth parent for the exact 8 retained guards."""\n    from hia.tests.worker_audit_verified_fourteenth_parent import verified_fourteenth_suite\n    return verified_fourteenth_suite(loader, Path(__file__), kind="path_format")\n', b''), 'test_worker_retry_main_original.py': (b'\n\ndef load_tests(loader, standard_tests, pattern):\n    """Use the verified fourteenth parent for the exact 16 retained guards."""\n    from hia.tests.worker_audit_verified_fourteenth_parent import verified_fourteenth_suite\n    return verified_fourteenth_suite(loader, Path(__file__), kind="retry_main")\n', b'')}
ACTIVE_TESTS = {'test_worker_audit_original.py': (40733, '67e6df2db1e9a2e7291cf75c0e4e547e05142578386081cf50e10eb7d5acecb1'), 'test_worker_audit_index_original.py': (22257, '30f78f13c7cb2a8e254227ef1effb299eaf8e54321e6ac3968371e6c8ef4cdb5'), 'test_worker_audit_jsonl_original.py': (25476, 'd7554d11b252d93087a5de5fae39720114dde337f64959951faf72d72c266d8a'), 'test_worker_audit_provenance_original.py': (27239, '3b1f52010fb7e2fed359479a29d1e58768eef7bd81747a9b3f9df20ddc1c674c'), 'test_worker_audit_query_original.py': (27096, 'b05cd8ce55c865d58eacc56e9142facec8b9f47cf2e6bf76b21d5ef903461e7b'), 'test_worker_audit_index_validation_original.py': (31307, '32e2e7d11ccb84517f16a3550f127956e5915da824b10020598ad2d8c462cf75'), 'test_worker_audit_lookup_original.py': (32843, '2071aeeed07712b75491e73d4a4cedf3f5094d138cb20f012e62e94d68f44071'), 'test_worker_audit_query_offsets_original.py': (33995, '794c26101ec9de82214bcaf5553b0c1f930087cda6bc12f0f14ba75de0091e6e'), 'test_worker_audit_path_format_original.py': (9816, '5d3119af393972e843d6c36bc6cf13e4dd016f2d37ef8c6849d333924642c73c'), 'test_worker_retry_main_original.py': (13393, '51aa1fd4410cb2818b2262c16a0f86d93e8c1bd9b958162f905df52adac9dcd5')}

# Separate Python process prevents module/table aliases leaking into current
# readers. No old module is imported into the active qualification scope.
CHILD = """
import json, sys, unittest
class Result(unittest.TextTestResult):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs); self.passed=[]
    def addSuccess(self,test):
        super().addSuccess(test); self.passed.append(test.id())
suite=unittest.defaultTestLoader.loadTestsFromName(sys.argv[1])
result=unittest.TextTestRunner(verbosity=1,resultclass=Result).run(suite)
print(json.dumps({"run":result.testsRun,"passed":result.passed,
                  "failures":len(result.failures),"errors":len(result.errors),
                  "skipped":len(result.skipped),"expected_failures":len(result.expectedFailures),
                  "unexpected_successes":len(result.unexpectedSuccesses)},sort_keys=True))
sys.exit(0 if result.wasSuccessful() else 1)
"""

def fixture_sources(root):
    # Exact retained support directory roster, excluding generated/cache files.
    dirs = ("hia/tests", "hia/src/worker_agent", "hia/platform", "hia/tools",
            "trillionnium/crates/trnm-worker-agent/src",
            "trillionnium/crates/trnm-worker-task-state-boundary/src")
    result = {}
    for directory in dirs:
        for path in (root / directory).rglob("*"):
            if path.is_dir() or "__pycache__" in path.parts or path.suffix not in {".py", ".hepta", ".rs", ".md", ".json", ".toml"}:
                continue
            relative = path.relative_to(root).as_posix()
            result[relative] = projection.read_regular(path)
    for relative in ("hia/toolchain.lock.json",):
        result[relative] = projection.read_regular(root / relative)
    return result

def run_kind(root, kind, *, timeout=240):
    root = Path(root)
    projection.require(kind in KINDS, "unknown verified fourteenth guard family")
    live, prior = projection.capture(root)
    active_binding = projection.binding(root)
    projection.require(active_binding["shell_program_projection_applied"] is True,
                       "active shell binding absent")
    material = fixture_sources(root)
    parent_tests = {}
    for name, expected in PARENT_TESTS.items():
        relative = "hia/tests/" + name
        raw = material[relative]
        selected, parent_hook = HOOKS[name]
        projection.require(projection.identity(raw) == tuple(ACTIVE_TESTS[name])
                           and raw.count(selected) == 1,
                           "active historical guard hook differs: " + relative)
        recovered = raw.replace(selected, parent_hook, 1)
        projection.require(projection.identity(recovered) == tuple(expected),
                           "old guard source differs: " + relative)
        parent_tests[relative] = recovered
    parent_support = {}
    for relative, expected in PARENT_SUPPORT.items():
        raw = material[relative]
        if relative in projection.leaf_integration.SOURCES:
            raw = projection.leaf_integration.inverse(relative, raw)
        projection.require(projection.identity(raw) == tuple(expected),
                           "old guard support source differs: " + relative)
        parent_support[relative] = raw
    original = {**material, **prior, **parent_tests, **parent_support,
                "hia/tests/worker_audit_original.py": live[projection.CAPSULE],
                "hia/tests/worker_retry_main_original.py": material["hia/tests/worker_retry_main_fourteenth_parent_original.py"]}
    with tempfile.TemporaryDirectory(prefix="trnm-worker-verified-fourteenth-") as name:
        fixture = Path(name)
        for relative, raw in original.items():
            projection.write(fixture, relative, raw)
        filename, count = KINDS[kind]
        module = "hia.tests." + filename.removesuffix(".py")
        env = os.environ.copy()
        env.update(PYTHONPATH=str(fixture), PYTHONDONTWRITEBYTECODE="1")
        result = subprocess.run([sys.executable, "-B", "-c", CHILD, module],
                                cwd=fixture, env=env, capture_output=True, text=True,
                                timeout=timeout)
        projection.require(result.returncode == 0,
                           "verified fourteenth guards failed: " + kind + "\n" + result.stderr + result.stdout)
        report = json.loads(result.stdout.splitlines()[-1])
        projection.require(report["run"] == count
                           and len(report["passed"]) == count
                           and len(set(report["passed"])) == count
                           and all(report[key] == 0 for key in
                                   ("failures","errors","skipped","expected_failures","unexpected_successes")),
                           "historical test denominator or result differs: " + kind)
        projection.require(all(projection.read_regular(fixture / relative) == raw
                               for relative, raw in original.items()),
                           "fourteenth parent fixture changed during tests")
    projection.require(projection.capture(root) == (live, prior),
                       "active shell source changed during history")
    projection.require(fixture_sources(root) == material,
                       "active guard support changed during history")
    return report

class _ReportedHistoricalTest(unittest.TestCase):
    """A result identity for a real test already executed in the subprocess."""
    def __init__(self, name):
        super().__init__("runTest")
        self.name = name

    def id(self):
        return self.name

    def __str__(self):
        return self.name

    def runTest(self):
        raise RuntimeError("historical test receipts are reported only by their verified suite")


class VerifiedFourteenthSuite(unittest.TestSuite):
    def __init__(self, root, kind):
        super().__init__()
        self.root, self.kind = Path(root), kind

    def countTestCases(self):
        return KINDS[self.kind][1]

    def run(self, result, debug=False):
        if result.shouldStop:
            return result
        try:
            report = run_kind(self.root, self.kind)
        except BaseException:
            if debug:
                raise
            failure = _ReportedHistoricalTest("verified-fourteenth:" + self.kind)
            result.startTest(failure)
            try:
                result.addError(failure, sys.exc_info())
            finally:
                result.stopTest(failure)
            return result
        for name in report["passed"]:
            test = _ReportedHistoricalTest(name)
            result.startTest(test)
            try:
                result.addSuccess(test)
            finally:
                result.stopTest(test)
        return result


def verified_fourteenth_suite(loader, tests_path=None, *, kind, root=ROOT):
    projection.require(kind in KINDS, "unknown verified fourteenth guard family")
    filename, _ = KINDS[kind]
    path = Path(root) / "hia/tests" / filename
    tests_path = path if tests_path is None else Path(tests_path)
    projection.require(projection.identity(projection.read_regular(tests_path)) == ACTIVE_TESTS[filename],
                       "active historical guard invocation identity differs")
    return VerifiedFourteenthSuite(root, kind)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=tuple(KINDS))
    args = parser.parse_args()
    results = {kind: run_kind(ROOT, kind) for kind in ([args.kind] if args.kind else KINDS)}
    print(json.dumps({"active_shell":True,"prior_guard_count":sum(r["run"] for r in results.values()),
                      "results":results},indent=2,sort_keys=True))

if __name__ == "__main__":
    main()
