"""Complete inherited typed suite, immutable machines, and publication controls."""
import ast
from pathlib import Path
import tempfile
import unittest

from hia.tests import mempool_typed_phases_current_scope_v3 as scope


def fixture(root, *, full=False):
    names = set(scope.publication(scope.ROOT)) if full else {*scope.ORIGINALS, scope.CURRENT}
    for name in names:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(scope.read(scope.ROOT / name))
        target.chmod(0o644)


class CurrentTypedPhasesScopeTestsV3(unittest.TestCase):
    def test_actual_complete_three_method_successor(self):
        proof = scope.verify()
        self.assertEqual(proof["status"], "PASS_COMPLETE_THREE_METHOD_SUCCESSOR_V3")
        self.assertEqual(proof["finite_edits"], 9)
        self.assertEqual(proof["edit_sites"], 10)
        original = scope.read(scope.ROOT / scope.HISTORICAL)
        current = scope.read(scope.ROOT / scope.CURRENT)
        self.assertEqual(current, scope.successor(original))
        methods, assertions = [], []
        for raw in (original, current):
            tree = ast.parse(raw)
            methods.append(sorted(node.name for node in ast.walk(tree)
                                  if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")))
            assertions.append(sorted(node.attr for node in ast.walk(tree)
                                     if isinstance(node, ast.Attribute) and node.attr.startswith("assert")))
        self.assertEqual(methods[0], ["test_direct_and_selfhost_phases",
                                    "test_ordinary_cargo_public_api_and_lazy_callbacks",
                                    "test_source_and_profile_refusals"])
        self.assertEqual(methods[1], methods[0])
        self.assertEqual(assertions[1], assertions[0])
        self.assertNotIn(b"skipTest", current)
        self.assertNotIn(b"@unittest.skip", current)

    def test_original_or_observer_or_machine_mutation_refuses(self):
        with self.assertRaisesRegex(ValueError, "Complete historical"):
            scope.successor(scope.read(scope.ROOT / scope.HISTORICAL) + b"\n")
        for name in scope.ORIGINALS:
            with self.subTest(path=name), tempfile.TemporaryDirectory(prefix="m05-retained-source-") as temp:
                root = Path(temp).resolve()
                fixture(root)
                scope.verify(root)
                with (root / name).open("ab") as stream:
                    stream.write(b"\n")
                with self.assertRaisesRegex(ValueError, "Complete original"):
                    scope.verify(root)

    def test_missing_assertions_methods_and_skip_injection_refuse(self):
        current = scope.read(scope.ROOT / scope.CURRENT)
        changes = (
            current + b"\n",
            current.replace(b"self.assertEqual(answer.value, expected, (backend, raw.hex()))",
                            b"self.assertTrue(True)"),
            current.replace(b"def test_direct_and_selfhost_phases", b"def omitted_direct_and_selfhost_phases"),
            current.replace(b"cases = phase_cases()", b'self.skipTest("environment")\n        cases = phase_cases()'),
            current.replace(b'for backend in ["direct", "selfhost"]:', b'for backend in ["selfhost"]:'),
            current.replace(b'for trace in [b"DC", b"DCD", b"DCDS", b"DCDSB", b"DCDSBN", b"DCDSBNR", b"DCDSBNRF"]:',
                            b'for trace in []:'),
        )
        with tempfile.TemporaryDirectory(prefix="m05-complete-successor-") as temp:
            root = Path(temp).resolve()
            fixture(root)
            scope.verify(root)
            for changed in changes:
                with self.subTest(sha256=scope.identity(changed)["sha256"]):
                    self.assertNotEqual(changed, current)
                    (root / scope.CURRENT).write_bytes(changed)
                    with self.assertRaisesRegex(ValueError, "Complete three-method"):
                        scope.verify(root)

    def test_exact_finite_source_epoch_reconstruction(self):
        for name in scope.CHANGED:
            current = scope.read(scope.ROOT / name)
            original = scope.historical_source(name, current)
            self.assertEqual(scope.identity(original)["sha256"], scope.HISTORICAL_SOURCE[name])
            self.assertNotEqual(original, current)
            for changed in (current + b"\n", original):
                with self.assertRaisesRegex(ValueError, "Complete current"):
                    scope.historical_source(name, changed)

    def test_exact_publication_and_original_guard_bodies_hold(self):
        publication = scope.publication()
        self.assertEqual(len(publication), scope.SOURCE_COUNT + 5)
        self.assertTrue(set(scope.ORIGINALS) <= set(publication))
        self.assertIn(scope.CURRENT, publication)
        self.assertIn(scope.CURRENT_MANIFEST, publication)
        self.assertIn(scope.CRATE + "native/current_source_v3_delta.manifest", publication)
        self.assertEqual(scope.pin(scope.ROOT / scope.HISTORICAL_MANIFEST)["sha256"],
                         scope.HISTORICAL_MANIFEST_SHA)

    def test_publication_source_roster_and_archive_mutations_refuse(self):
        changes = (
            (scope.CURRENT, lambda raw: raw + b"\n"),
            (scope.CURRENT_MANIFEST, lambda raw: raw + b"extra\n"),
            (scope.CURRENT_MANIFEST, lambda raw: b"\n".join(raw.split(b"\n")[:-2]) + b"\n"),
            (scope.CRATE + "native/current_source_v3_delta.manifest", lambda raw: raw + b"extra\n"),
            (scope.HISTORICAL_MANIFEST, lambda raw: raw + b"extra\n"),
            (scope.CRATE + "build.rs", lambda raw: raw + b"\n"),
            (scope.CRATE + "native/typed_metadata_v2_selfhost.hex",
             lambda raw: (b"0" if raw[:1] != b"0" else b"1") + raw[1:]),
        )
        with tempfile.TemporaryDirectory(prefix="m05-publication-refusals-") as temp:
            root = Path(temp).resolve()
            fixture(root, full=True)
            scope.publication(root)
            for name, mutate in changes:
                with self.subTest(path=name):
                    path = root / name
                    original = path.read_bytes()
                    try:
                        path.write_bytes(mutate(original))
                        with self.assertRaises(ValueError):
                            scope.publication(root)
                    finally:
                        path.write_bytes(original)
            scope.publication(root)


if __name__ == "__main__":
    unittest.main()
