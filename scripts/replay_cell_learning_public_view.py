"""Opt-in public fixture replay. The original-source and custody gates stay closed."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

import cell_learning_completion_redacted_view as view
import test_cell_learning_completion_join as original
import test_cell_learning_completion_redacted_view as controls

# Seven original modules plus the two public fixture projection modules.
# No call to the private requalification program takes place here.
PINS = {
    "capture_cell_learning_completion.py": "5eb06b45493b3b0667c028faae29e5aa4e6bb70bbf3d376f5fbca9a7be719f31",
    "cell_adoption_readback.py": "883226d303ee23613b7580e3549653db160175c473c51a49b3e49409426bdf17",
    "cell_learning_completion_join.py": "8343d5bada4f1a4188201f7e9a252919449f96644ca9ab4515c8e2424c542f09",
    "cell_learning_completion_redacted_view.py": "1834636b7a73de23362d37a676020e3ca63a2cded03d7d474c141cde31a98ace",
    "cell_learning_iteration_join.py": "dae48842510ff454b7a8bcdef71576ec7e6d0d6d22e31cb819ea300fa608e230",
    "cell_learning_scope_join.py": "aae4af0b6e4f0e1f776055251f74758317254a575496e3267a589c3078657cca",
    "test_cell_learning_completion_join.py": "2198a79f062a5852cebd5a19d64421b08a43ba7e69096f282721dc7ddc407b2b",
    "test_cell_learning_completion_redacted_view.py": "498b6af40d12e199a10fbed012e978842d33cd9691bc333c6d37120cbc9065fb",
    "test_cell_learning_iteration_join.py": "64980f42a4e4b4115097c653cb66f42f7e3010d6f7eb9da5140bd0a6d0c36666"
}
HERE = Path(__file__).resolve().parent
FIXTURES = original.FIXTURES


def check_inputs():
    for name, digest in PINS.items():
        if sha256((HERE / name).read_bytes()).hexdigest() != digest:
            raise ValueError("public replay module changed: " + name)
    raw = (FIXTURES / "fixture-manifest.json").read_bytes()
    log = (FIXTURES / "native.stdout").read_bytes()
    projection = view.review_redacted_completion_log(log, raw, view_schema=view.SCHEMA)
    manifest = json.loads(raw)
    if (manifest["scope"] != "original-native-engineering-fixtures-not-production"
            or manifest["pins_are_fixture_derived"] is not True
            or projection["qualification"] != "HOLD_NO_GO"
            or projection["served_log_is_original_stdout"] is not False):
        raise ValueError("wrong public fixture scope")
    paths = {"fixture-manifest.json", "native.stdout"}
    for phase, record in manifest["exports"].items():
        for name, digest in record["files"].items():
            if sha256((FIXTURES / name).read_bytes()).hexdigest() != digest:
                raise ValueError("public fixture member changed: " + name)
            paths.add(name)
        captures = projection["captures"][phase]
        if captures.keys() != record["captures"].keys():
            raise ValueError("capture set changed")
        for kind, point in captures.items():
            start, length = point["byte_offset"], point["byte_length"]
            member = (FIXTURES / (phase + view.SUFFIX[kind])).read_bytes()
            if len(member) != length or log[start:start + length] != member:
                raise ValueError("public fixture slice differs")
    if len(paths) != 32 or projection["original_json_exports_verified"] != 10:
        raise ValueError("public fixture census changed")
    return projection


class PublicProjectionTests(original.CompletedNativeLearningTests):
    """Inherit every test body. Explicitly select a different fixture setup."""

    @classmethod
    def setUpClass(cls):
        projection = check_inputs()
        # The one capture-offset test consumes this index. It cannot represent
        # an original manifest or serve as input to any qualification interface.
        cls.manifest = {
            "schema": projection["schema"],
            "native_source": projection["native_source"],
            "exports": {phase: {"captures": spans}
                        for phase, spans in projection["captures"].items()},
        }


def main():
    loader = unittest.TestLoader()
    a = loader.loadTestsFromTestCase(PublicProjectionTests)
    b = loader.loadTestsFromModule(controls)
    if (a.countTestCases(), b.countTestCases()) != (13, 10) or loader.errors:
        raise RuntimeError("public replay test roster changed")
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([a, b]))
    ok = result.wasSuccessful() and result.testsRun == 23 and not (
        result.skipped or result.expectedFailures or result.unexpectedSuccesses)
    print(json.dumps(dict(public_projection_passed=ok, tests_run=result.testsRun,
                          original_stdout_checked=False, actor_reexecuted=False,
                          independent_control_accepted=False, production_activation=False,
                          qualification="HOLD_NO_GO"), sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
