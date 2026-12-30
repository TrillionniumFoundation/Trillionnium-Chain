"""Execute exact prior Worker audit guards only under a strict parent view."""
import argparse
import ast
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import select
import signal
import time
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


# The same fully verified fixture and nested suites execute in this child.
# The control pipe grants one original method at a time; it never grants a
# result.  Result events come only from unittest while the original body runs.
CHILD = r"""
import ast, hashlib, inspect, json, os, sys, textwrap, traceback, unittest
events = os.fdopen(int(sys.argv[2]), "w", buffering=1)
commands = os.fdopen(int(sys.argv[3]), "r")
request = json.loads(open(sys.argv[4], encoding="utf-8").read())
sequence = 0
def emit(event, **fields):
    global sequence
    events.write(json.dumps(dict(event=event, sequence=sequence,
                                 session=request["session"], **fields),
                            sort_keys=True) + "\n")
    events.flush()
    sequence += 1
def require(value, message):
    if not value:
        raise RuntimeError(message)
def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            require(isinstance(item, unittest.TestCase), "unexpected historical case")
            yield item
def body_record(test):
    method = getattr(type(test), test._testMethodName)
    node = ast.parse(textwrap.dedent(inspect.getsource(method))).body[0]
    digest = hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()
    code = method.__code__
    raw = open(code.co_filename, "rb").read()
    return {"body_sha256": digest, "source_file": code.co_filename,
            "source_file_sha256": hashlib.sha256(raw).hexdigest(),
            "first_line": code.co_firstlineno,
            "class": type(test).__name__, "method": test._testMethodName,
            "historical_id": test.id()}
try:
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromName(sys.argv[1])
    require(not loader.errors, "historical loader errors: " + repr(loader.errors))
    cases = list(flatten(suite))
    expected = request["cases"]
    require(len(cases) == suite.countTestCases() == len(expected),
            "historical collection denominator differs")
    bindings = []
    for test, wanted in zip(cases, expected):
        actual = body_record(test)
        require(all(actual[key] == wanted[key] for key in ("class", "method", "body_sha256")),
                "original historical method body or order differs: " + test.id())
        bindings.append(dict(actual, source_id=wanted["source_id"]))
    require(len({row["historical_id"] for row in bindings}) == len(bindings),
            "duplicate historical method")
    by_id = {row["historical_id"]: row for row in bindings}
    emit("ready", bindings=bindings, pid=os.getpid())
    class Result(unittest.TextTestResult):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.passed = []
            self.started = []
            self.finished = []
        def event(self, kind, test, **fields):
            row = by_id.get(test.id())
            emit(kind, historical_id=test.id(),
                 source_id=None if row is None else row["source_id"], **fields)
        def startTest(self, test):
            row = by_id.get(test.id())
            require(row is not None, "uncollected original test started")
            command = commands.readline()
            require(bool(command), "historical caller closed before method execution")
            command = json.loads(command)
            require(command == {"run": row["source_id"], "session": request["session"]},
                    "missing, reordered or repeated original method command")
            require(len(self.started) < len(bindings)
                    and test.id() == bindings[len(self.started)]["historical_id"],
                    "original method execution order differs")
            self.started.append(test.id())
            self.event("start", test)
            super().startTest(test)
        def stopTest(self, test):
            super().stopTest(test)
            self.finished.append(test.id())
            self.event("stop", test)
        def addSuccess(self, test):
            super().addSuccess(test)
            self.passed.append(test.id())
            self.event("success", test)
        def diagnostic(self, kind, test, err):
            self.event(kind, test, detail="".join(traceback.format_exception(*err)),
                       exception_type=err[0].__module__ + "." + err[0].__qualname__)
        def addFailure(self, test, err):
            super().addFailure(test, err)
            self.diagnostic("failure", test, err)
        def addError(self, test, err):
            super().addError(test, err)
            self.diagnostic("error", test, err)
        def addSkip(self, test, reason):
            super().addSkip(test, reason)
            self.event("skip", test, reason=reason)
        def addExpectedFailure(self, test, err):
            super().addExpectedFailure(test, err)
            self.diagnostic("expected_failure", test, err)
        def addUnexpectedSuccess(self, test):
            super().addUnexpectedSuccess(test)
            self.event("unexpected_success", test)
        def addSubTest(self, test, subtest, err):
            super().addSubTest(test, subtest, err)
            self.event("subtest", test, subtest_id=subtest.id(),
                       detail=None if err is None else "".join(traceback.format_exception(*err)),
                       failure=False if err is None else issubclass(err[0], test.failureException),
                       exception_type=None if err is None else err[0].__module__ + "." + err[0].__qualname__)
    result = unittest.TextTestRunner(verbosity=1, resultclass=Result).run(suite)
    report = {"run": result.testsRun, "passed": result.passed,
              "started": result.started, "finished": result.finished,
              "failures": len(result.failures), "errors": len(result.errors),
              "skipped": len(result.skipped), "expected_failures": len(result.expectedFailures),
              "unexpected_successes": len(result.unexpectedSuccesses)}
    print(json.dumps(report, sort_keys=True), flush=True)
    emit("done", report=report)
    sys.exit(0 if result.wasSuccessful() else 1)
except BaseException as error:
    if not isinstance(error, SystemExit):
        emit("fatal", detail=traceback.format_exc(),
             exception_type=type(error).__module__ + "." + type(error).__qualname__)
    raise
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

@contextmanager
def _leaf_parent_view(root, kind):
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
        try:
            yield fixture
        finally:
            projection.require(all(projection.read_regular(fixture / relative) == raw
                                   for relative, raw in original.items()),
                               "fourteenth parent fixture changed during tests")
            projection.require(projection.capture(root) == (live, prior),
                               "active shell source changed during history")
            projection.require(fixture_sources(root) == material,
                               "active guard support changed during history")


@contextmanager
def _parent_view(root, kind):
    from hia.tests.worker_audit_arm_source_view_v1 import current_view, PROOF

    with current_view(root) as current:
        with _leaf_parent_view(current, kind) as fixture:
            proof = projection.read_regular(current / PROOF)
            (fixture / PROOF).write_bytes(proof)
            try:
                yield fixture
            finally:
                projection.require(projection.read_regular(fixture / PROOF) == proof,
                                   "current Worker source admission changed during history")


def source_cases(root, kind):
    """Collect exact source methods without importing a historical module."""
    projection.require(kind in KINDS, "unknown verified fourteenth guard family")
    filename, count = KINDS[kind]
    raw = projection.read_regular(Path(root) / "hia/tests" / filename)
    projection.require(projection.identity(raw) == ACTIVE_TESTS[filename],
                       "active historical guard invocation identity differs")
    module = "hia.tests." + filename.removesuffix(".py")
    rows = []
    for node in ast.parse(raw, filename=filename).body:
        if not isinstance(node, ast.ClassDef):
            continue
        methods = [item for item in node.body
                   if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                   and item.name.startswith("test")]
        if not methods:
            continue
        projection.require(any(isinstance(base, ast.Attribute)
                               and isinstance(base.value, ast.Name)
                               and base.value.id == "unittest" and base.attr == "TestCase"
                               for base in node.bases),
                           "historical collection requires an exact original TestCase")
        for method in methods:
            rows.append({"source_id": module + "." + node.name + "." + method.name,
                         "class": node.name, "method": method.name,
                         "body_sha256": sha256(ast.dump(method, include_attributes=False).encode()).hexdigest()})
    rows.sort(key=lambda row: row["source_id"])
    projection.require(len(rows) == count
                       and len({row["source_id"] for row in rows}) == count,
                       "original source method denominator differs: " + kind)
    return rows


class _ReportedHistoricalTest(unittest.TestCase):
    """An explicit identity for a remote diagnostic, never a passing stub."""
    def __init__(self, name):
        super().__init__("runTest")
        self.name = name

    def id(self):
        return self.name

    def __str__(self):
        return self.name

    def runTest(self):
        raise RuntimeError("historical diagnostic identities cannot execute tests")


class _HistoricalFailure(AssertionError):
    pass


class _HistoricalError(RuntimeError):
    pass


def _remote_error(event, *, failure=False):
    cls = _HistoricalFailure if failure else _HistoricalError
    message = (event.get("historical_id", "historical family") + "\n"
               + event.get("exception_type", "remote protocol error") + "\n"
               + event.get("detail", "historical execution did not complete"))
    return cls, cls(message), None


class _FamilyExecution:
    """One original fixture, nested suite stack and 240-second child deadline."""
    def __init__(self, root, kind, rows, timeout=240):
        self.root, self.kind, self.rows = Path(root), kind, rows
        self.timeout = timeout
        self.position = 0
        self.process = None
        self.view = None
        self.reader = self.writer = None
        self.output = self.diagnostics = None
        self.buffer = b""
        self.events = []
        self.invocations = []
        self.bindings = []
        self.source_admission = None
        self.report = None
        self.stdout_raw = self.stderr_raw = b""
        self.closed = self.complete = self.failed = False
        self.session = os.urandom(24).hex()

    def remaining(self):
        value = self.deadline - time.monotonic()
        if value <= 0:
            raise subprocess.TimeoutExpired("verified-fourteenth:" + self.kind, self.timeout)
        return value

    def read_event(self):
        while b"\n" not in self.buffer:
            ready, _, _ = select.select([self.reader], [], [], self.remaining())
            if not ready:
                raise subprocess.TimeoutExpired("verified-fourteenth:" + self.kind, self.timeout)
            block = os.read(self.reader, 65536)
            projection.require(bool(block), "historical event stream ended before completion")
            self.buffer += block
            projection.require(len(self.buffer) <= 16 * 1024 * 1024,
                               "historical protocol record exceeds its bound")
        raw, self.buffer = self.buffer.split(b"\n", 1)
        event = json.loads(raw)
        projection.require(type(event) is dict and event.get("session") == self.session
                           and type(event.get("sequence")) is int
                           and event["sequence"] == len(self.events),
                           "historical event identity or sequence differs")
        self.events.append(event)
        return event

    def begin(self):
        self.view = _parent_view(self.root, self.kind)
        fixture = self.view.__enter__()
        self.source_admission = json.loads(projection.read_regular(
            fixture / "verified-fourteenth-current-source.json"))
        request = fixture / "verified-fourteenth-request.json"
        request.write_text(json.dumps({"session": self.session, "cases": self.rows},
                                      sort_keys=True) + "\n")
        scratch = fixture / "verified-fourteenth-owned-temporary"
        scratch.mkdir()
        self.output = tempfile.TemporaryFile(dir=fixture)
        self.diagnostics = tempfile.TemporaryFile(dir=fixture)
        child_reader, self.writer = os.pipe()
        self.reader, child_writer = os.pipe()
        env = os.environ.copy()
        env.update(PYTHONPATH=str(fixture), PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(scratch))
        module = "hia.tests." + KINDS[self.kind][0].removesuffix(".py")
        self.deadline = time.monotonic() + self.timeout
        try:
            self.process = subprocess.Popen(
                [sys.executable, "-B", "-c", CHILD, module, str(child_writer),
                 str(child_reader), str(request)], cwd=fixture, env=env,
                pass_fds=(child_writer, child_reader), stdout=self.output,
                stderr=self.diagnostics, start_new_session=True)
        finally:
            os.close(child_reader)
            os.close(child_writer)
        event = self.read_event()
        if event.get("event") == "fatal":
            raise _HistoricalError(event["detail"])
        projection.require(event.get("event") == "ready"
                           and event.get("pid") == self.process.pid,
                           "historical subprocess did not admit the original method roster")
        self.bindings = event["bindings"]
        projection.require(len(self.bindings) == len(self.rows), "historical binding count differs")
        for actual, wanted in zip(self.bindings, self.rows):
            projection.require(all(actual.get(key) == value for key, value in wanted.items()),
                               "historical method source binding differs")
        projection.require(len({row["historical_id"] for row in self.bindings}) == len(self.rows),
                           "historical method identities are repeated")

    def relay(self, result, case, event):
        kind = event["event"]
        if kind == "failure":
            result.addFailure(case, _remote_error(event, failure=True))
        elif kind == "error":
            result.addError(case, _remote_error(event))
        elif kind == "skip":
            result.addSkip(case, event["reason"])
        elif kind == "expected_failure":
            result.addExpectedFailure(case, _remote_error(event, failure=True))
        elif kind == "unexpected_success":
            result.addUnexpectedSuccess(case)
        elif kind == "subtest":
            historical = event["historical_id"]
            observed = event["subtest_id"]
            projection.require(observed.startswith(historical), "historical subtest identity differs")
            subtest = _ReportedHistoricalTest(case.id() + observed[len(historical):])
            error = None if event["detail"] is None else _remote_error(event, failure=event["failure"])
            result.addSubTest(case, subtest, error)
        else:
            raise ValueError("unexpected historical outcome: " + str(kind))

    def finish(self, result):
        while True:
            event = self.read_event()
            kind = event.get("event")
            if kind == "done":
                self.report = event["report"]
                break
            if kind == "fatal":
                raise _HistoricalError(event["detail"])
            projection.require(event.get("source_id") is None and kind in {
                "error", "failure", "skip", "expected_failure", "unexpected_success"},
                "historical event followed the final method outside its fixture lifecycle")
            self.relay(result, _ReportedHistoricalTest(event["historical_id"]), event)
        code = self.process.wait(timeout=self.remaining())
        self.close()
        parsed = json.loads(self.stdout_raw.decode().splitlines()[-1])
        projection.require(parsed == self.report, "historical stdout and event receipts differ")
        ids = [row["historical_id"] for row in self.bindings]
        report = self.report
        for key, event_name in (("started", "start"), ("finished", "stop"), ("passed", "success")):
            projection.require(report[key] == [event["historical_id"] for event in self.events
                                               if event["event"] == event_name],
                               "historical summary differs from actual per-method events")
        projection.require(code == 0 and report["run"] == len(ids)
                           and report["passed"] == report["started"] == report["finished"] == ids
                           and all(report[key] == 0 for key in (
                               "failures", "errors", "skipped", "expected_failures",
                               "unexpected_successes")),
                           "historical test denominator or result differs: " + self.kind)
        self.complete = True

    def run_case(self, case, result, debug=False):
        observed_start = observed_stop = False
        success = False
        invocation = {"source_id": case.id(), "entered_ns": time.monotonic_ns(),
                      "first_event": len(self.events)}
        self.invocations.append(invocation)
        try:
            projection.require(not self.closed and not self.failed
                               and self.position < len(self.rows)
                               and case.id() == self.rows[self.position]["source_id"],
                               "missing, reordered or repeated historical case invocation")
            if self.process is None:
                self.begin()
            command = (json.dumps({"run": case.id(), "session": self.session},
                                  sort_keys=True) + "\n").encode()
            projection.require(os.write(self.writer, command) == len(command),
                               "incomplete historical method command")
            outcomes = 0
            terminal = False
            subtest_errors = False
            while True:
                event = self.read_event()
                kind = event.get("event")
                if kind == "fatal":
                    raise _HistoricalError(event["detail"])
                if event.get("source_id") is None and kind in {
                        "error", "failure", "skip", "expected_failure", "unexpected_success"}:
                    self.relay(result, _ReportedHistoricalTest(event["historical_id"]), event)
                    continue
                projection.require(event.get("source_id") == case.id()
                                   and event.get("historical_id")
                                   == self.bindings[self.position]["historical_id"],
                                   "historical result belongs to a different original method")
                if kind == "start":
                    projection.require(not observed_start and not observed_stop,
                                       "repeated historical start")
                    observed_start = True
                    result.startTest(case)
                elif kind == "stop":
                    projection.require(observed_start and not observed_stop and (terminal or subtest_errors),
                                       "missing or repeated historical finish")
                    observed_stop = True
                    self.position += 1
                    if self.position == len(self.rows):
                        self.finish(result)
                    if success:
                        result.addSuccess(case)
                    break
                else:
                    projection.require(observed_start and not observed_stop,
                                       "historical outcome outside actual execution")
                    if kind == "success":
                        projection.require(not terminal and not subtest_errors,
                                           "repeated historical success")
                        success = terminal = True
                    else:
                        projection.require(not success, "historical result follows a success")
                        self.relay(result, case, event)
                        if kind != "subtest":
                            terminal = True
                        elif event["detail"] is not None:
                            subtest_errors = True
                    outcomes += 1
        except BaseException:
            self.failed = True
            if debug:
                raise
            result.addError(case, sys.exc_info())
        finally:
            invocation.update(returned_ns=time.monotonic_ns(), next_event=len(self.events),
                              pid=None if self.process is None else self.process.pid,
                              observed_start=observed_start, observed_stop=observed_stop)
            # Never invent a finish for a timed-out or missing child event.
            if observed_stop:
                result.stopTest(case)
            if self.failed and not self.closed:
                try:
                    self.close()
                except BaseException:
                    if debug:
                        raise
                    result.addError(case, sys.exc_info())
        return result

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            if self.writer is not None:
                os.close(self.writer)
                self.writer = None
            if self.process is not None and self.process.poll() is None:
                try:
                    self.process.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(self.process.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                    try:
                        self.process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        try:
                            os.killpg(self.process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        self.process.wait()
        finally:
            try:
                if self.reader is not None:
                    os.close(self.reader)
                    self.reader = None
                for attribute, destination in (("output", "stdout_raw"),
                                               ("diagnostics", "stderr_raw")):
                    stream = getattr(self, attribute)
                    if stream is not None:
                        stream.seek(0)
                        setattr(self, destination, stream.read())
                        stream.close()
                        setattr(self, attribute, None)
            finally:
                if self.view is not None:
                    view, self.view = self.view, None
                    view.__exit__(None, None, None)

    def finalize(self, result, debug=False):
        try:
            self.close()
            projection.require(self.complete, "historical family did not complete all original methods")
        except BaseException:
            if debug:
                raise
            result.addError(_ReportedHistoricalTest("verified-fourteenth:" + self.kind),
                            sys.exc_info())

    def __del__(self):
        # Discovery itself starts no process or fixture. An abandoned partially
        # consumed suite still owns, and must close, its original temporary view.
        if getattr(self, "process", None) is not None and not self.closed:
            try:
                self.close()
            except BaseException:
                pass


class _RemoteHistoricalCase(unittest.TestCase):
    """One collected source method whose body executes during this run call."""
    def __init__(self, family, row):
        super().__init__("runTest")
        self.family, self.row = family, row

    def id(self):
        return self.row["source_id"]

    def __str__(self):
        return self.id()

    def runTest(self):
        raise RuntimeError("original historical methods require their verified process")

    def run(self, result=None):
        if result is None:
            result = self.defaultTestResult()
        if result.shouldStop:
            return result
        return self.family.run_case(self, result)

    def debug(self):
        return self.family.run_case(self, self.defaultTestResult(), debug=True)


class VerifiedFourteenthSuite(unittest.TestSuite):
    def __init__(self, root, kind, *, timeout=240):
        self.root, self.kind = Path(root), kind
        rows = source_cases(root, kind)
        self.family = _FamilyExecution(root, kind, rows, timeout)
        module = "hia.tests." + KINDS[kind][0].removesuffix(".py")
        case_type = type("VerifiedHistoricalCase", (_RemoteHistoricalCase,), {"__module__": module})
        super().__init__(case_type(self.family, row) for row in rows)

    def run(self, result, debug=False):
        if result.shouldStop:
            return result
        try:
            return super().run(result, debug)
        finally:
            self.family.finalize(result, debug)


def run_kind(root, kind, *, timeout=240):
    suite = VerifiedFourteenthSuite(root, kind, timeout=timeout)
    result = suite.run(unittest.TestResult())
    projection.require(result.wasSuccessful() and not result.skipped
                       and not result.expectedFailures and suite.family.complete,
                       "verified fourteenth guards failed: " + kind + "\n"
                       + "\n".join(detail for _, detail in result.errors + result.failures))
    return suite.family.report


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
    print(json.dumps({"active_shell": True, "prior_guard_count": sum(r["run"] for r in results.values()),
                      "results": results}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
