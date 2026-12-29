"""Current Node17/18 discovery and exact source refusals; no native execution."""
import ast
import importlib
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
from hia.tests import node_init_current_test_fixtures as fixtures

ROOT = Path(__file__).resolve().parents[2]


class CurrentNodeFixtureTests(unittest.TestCase):
    def test_current_suites_preserve_their_complete_method_rosters(self):
        for version, name, classname in ((17, "marker", "NodeMarkerQualificationTests"),
                                         (18, "path", "NodePathQualificationTests")):
            source = ROOT / fixtures.SUITE_TRANSITIONS[version]["path"]
            retained = fixtures.retained_suite_source(source.read_bytes(), version)
            expected = sorted(method.name for node in ast.parse(retained).body
                              if isinstance(node, ast.ClassDef) and node.name == classname
                              for method in node.body if isinstance(method, ast.FunctionDef)
                              and method.name.startswith("test_"))
            module = importlib.import_module("hia.tests.test_node_init_" + name + "_validation_qualification")
            self.assertEqual(unittest.defaultTestLoader.getTestCaseNames(getattr(module, classname)), expected)
            self.assertEqual(len(expected), 23)
            self.assertIs(module.fixtures, fixtures)

    def test_finite_successor_refuses_deleted_methods_and_unrelated_edits(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            for version in (17, 18):
                transition = fixtures.SUITE_TRANSITIONS[version]
                raw = (ROOT / transition["path"]).read_bytes()
                retained = fixtures.retained_suite_source(raw, version)
                self.assertEqual([len(retained), fixtures.identity(retained)["sha256"]],
                                 transition["retained_pin"])
                repeated = retained.replace(transition["retained_import"], fixtures.CURRENT_FIXTURE_IMPORT, 1)
                repeated = repeated.replace(b'if __name__ == "__main__":\n',
                                            fixtures.fixture_registration(version) + b'if __name__ == "__main__":\n', 1)
                self.assertEqual(repeated, raw)
                method = next(node for node in ast.walk(ast.parse(raw))
                              if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"))
                lines = raw.splitlines(keepends=True)
                cases = {
                    "missing import": (raw.replace(fixtures.CURRENT_FIXTURE_IMPORT, b"", 1),
                                       "current Node suite import transition differs"),
                    "duplicate import": (raw.replace(fixtures.CURRENT_FIXTURE_IMPORT,
                                          fixtures.CURRENT_FIXTURE_IMPORT * 2, 1),
                                         "current Node suite import transition differs"),
                    "old import": (retained, "current Node suite import transition differs"),
                    "missing registration": (raw.replace(fixtures.fixture_registration(version), b"", 1),
                                             "current Node suite fixture registration differs"),
                    "duplicate registration": (raw.replace(fixtures.fixture_registration(version),
                                                fixtures.fixture_registration(version) * 2, 1),
                                               "current Node suite fixture registration differs"),
                    "deleted method": (b"".join(lines[:method.lineno - 1] + lines[method.end_lineno:]),
                                       "retained Node suite source differs"),
                    "changed refusal": (raw.replace(b"self.assertRaisesRegex(", b"self.assertRaises(", 1),
                                        "retained Node suite source differs"),
                    "unrelated edit": (raw + b"\n", "retained Node suite source differs"),
                }
                path = root / transition["path"]
                path.parent.mkdir(parents=True, exist_ok=True)
                for name, (bad, message) in cases.items():
                    with self.subTest(version=version, case=name):
                        self.assertNotEqual(bad, raw)
                        path.write_bytes(bad)
                        with patch.object(fixtures, "_execute", side_effect=AssertionError("must not execute")) as execute:
                            with self.assertRaisesRegex(ValueError, message):
                                fixtures.private_modules(root, version)
                        execute.assert_not_called()

    def test_helpers_ignore_bare_aliases_and_keep_versions_distinct(self):
        poison = {name: types.ModuleType("poison_" + name) for name in fixtures.LOCAL_MODULES}
        before = list(sys.path)
        with patch.dict(sys.modules, poison):
            loaded = {v: fixtures.private_modules(ROOT, v) for v in (17, 18)}
            for version, modules in loaded.items():
                for name, module in modules.items():
                    self.assertIs(sys.modules[name], poison[name])
                    self.assertTrue(module.__name__.startswith("_trnm_node_current_v" + str(version)))
            for name in set(loaded[17]) & set(loaded[18]):
                self.assertIsNot(loaded[17][name], loaded[18][name])
        self.assertEqual(sys.path, before)

    def test_original_artifact_checks_retain_their_bodies_and_refusals(self):
        source = (ROOT / fixtures.LEGACY_PATH).read_text()
        original = "\n\n".join(ast.get_source_segment(source, node) for node in ast.parse(source).body
                                if isinstance(node, ast.FunctionDef) and node.name in fixtures.ARTIFACT_FUNCTIONS) + "\n"
        self.assertEqual(fixtures.artifact_source(ROOT).replace("case.assertIn(version, (17, 18))",
                         "case.assertIn(version, (14, 15))"), original)
        for version in (17, 18):
            fixtures.assert_artifact_role_environments(self, ROOT, version)
            fixtures.assert_artifact_overwrite_isolation(self, ROOT, version)
            fixtures.assert_artifact_role_escape(self, ROOT, version)

    def test_drift_and_unknown_versions_are_refused_before_execution(self):
        for version in (True, "17", 14, 15, 16, 19, None):
            with self.assertRaisesRegex(ValueError, "unsupported current Node fixture version"):
                fixtures.private_modules(ROOT, version)
            with self.assertRaisesRegex(ValueError, "unsupported current Node fixture version"):
                fixtures.retained_suite_source(b"", version)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            for version in (17, 18):
                suite_path = root / fixtures.SUITE_TRANSITIONS[version]["path"]
                suite_path.parent.mkdir(parents=True, exist_ok=True)
                suite_path.write_bytes((ROOT / suite_path.relative_to(root)).read_bytes())
                row = fixtures.PROFILES[str(version)]
                for name in row["pins"]:
                    path = root / (row["prefix"] + name + ".py")
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes((ROOT / path.relative_to(root)).read_bytes())
                path.write_bytes(path.read_bytes() + b"\n")
                with patch.object(fixtures, "_execute", side_effect=AssertionError("must not execute")) as execute:
                    with self.assertRaisesRegex(ValueError, "source identity differs"):
                        fixtures.private_modules(root, version)
                execute.assert_not_called()
            path = root / fixtures.LEGACY_PATH
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ROOT / fixtures.LEGACY_PATH).read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "source identity differs"):
                fixtures.artifact_source(root)


    def test_git_reads_ignore_actual_descendant_tree_replacements(self):
        import os
        import subprocess
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            environment = {name: value for name, value in os.environ.items()
                           if not name.startswith("GIT_")}
            subprocess.run(["git", "-c", "core.fsmonitor=false", "init", "--bare", "--quiet",
                            "--object-format=sha1", str(root)], env=environment,
                           check=True, capture_output=True, timeout=30)

            def git(*arguments, input=None):
                return subprocess.run(["git", "-c", "core.fsmonitor=false", *arguments],
                                      cwd=root, env=environment, input=input, check=True,
                                      capture_output=True, timeout=30).stdout

            original_blob = git("hash-object", "-w", "--stdin", input=b"original fixture source\n").strip()
            replacement_blob = git("hash-object", "-w", "--stdin", input=b"replacement fixture source\n").strip()
            original_tree = git("mktree", input=b"100644 blob " + original_blob + b"\tfixture.rs\n").strip()
            replacement_tree = git("mktree", input=b"100644 blob " + replacement_blob + b"\tfixture.rs\n").strip()
            parent_tree = git("mktree", input=b"040000 tree " + original_tree + b"\tnested\n").strip().decode()
            expected = git("ls-tree", "-r", "-z", parent_tree)
            parent_bytes = git("cat-file", "tree", parent_tree)
            original_bytes = git("cat-file", "tree", original_tree.decode())
            git("replace", original_tree.decode(), replacement_tree.decode())
            self.assertNotEqual(git("ls-tree", "-r", "-z", parent_tree), expected)
            self.assertEqual(git("cat-file", "tree", parent_tree), parent_bytes)
            with patch.dict(os.environ, {"GIT_NO_REPLACE_OBJECTS": "0"}):
                self.assertEqual(fixtures._git(root, "ls-tree", "-r", "-z", parent_tree), expected)
                self.assertEqual(fixtures._git(root, "cat-file", "tree", original_tree.decode()),
                                 original_bytes)
            self.assertEqual(git("rev-parse", "refs/replace/" + original_tree.decode()).strip(),
                             replacement_tree)

    def test_historical_commit_and_exact_blob_controls_fail_before_view_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            view = Path(temporary).resolve()
            with patch.object(fixtures, "_git", return_value=b"wrong immutable commit\n"), \
                    patch.object(fixtures, "_write_new") as write:
                with self.assertRaisesRegex(ValueError, "retained Node fixture commit identity differs"):
                    fixtures._historical_view(ROOT, view)
                write.assert_not_called()
        body = b"exact historical test input"
        oid = fixtures._blob_identity(body)
        valid = (oid + " blob " + str(len(body)) + "\n").encode() + body + b"\n"
        with patch.object(fixtures, "_git", return_value=valid):
            self.assertEqual(fixtures._git_blobs(ROOT, [oid, oid]), {oid: body})
        cases = [
            ((oid + " missing\n").encode(), "exact Git blob is unavailable"),
            (valid.replace(body, b"x" + body[1:], 1), "Git blob bytes differ"),
            (valid + b"extra", "Git batch has extra data"),
        ]
        for raw, message in cases:
            with self.subTest(message=message), patch.object(fixtures, "_git", return_value=raw):
                with self.assertRaisesRegex(ValueError, message):
                    fixtures._git_blobs(ROOT, [oid])

    def test_retained_source_deltas_bind_complete_bytes_and_reverse_exactly(self):
        import copy
        for name, row in fixtures.RETAINED_FIXTURE_SOURCE_DELTAS.items():
            before = (ROOT / name).read_bytes()
            after = fixtures._retained_delta(before, row)
            self.assertEqual(fixtures.identity(after), row["after"])
            self.assertEqual(fixtures._retained_delta(after, row, False), before)
            with self.assertRaisesRegex(ValueError, "source delta input differs"):
                fixtures._retained_delta(before + b" ", row)
            missing = copy.deepcopy(row)
            missing["edits"].pop()
            with self.assertRaisesRegex(ValueError, "source delta output differs"):
                fixtures._retained_delta(before, missing)
            changed = copy.deepcopy(row)
            edit = changed["edits"][0]
            inserted = bytes.fromhex(edit["after_hex"])
            edit["after_hex"] = (b"x" + inserted[1:]).hex()
            with self.assertRaisesRegex(ValueError, "source delta output differs"):
                fixtures._retained_delta(before, changed)
            overlap = copy.deepcopy(row)
            overlap["edits"][0]["after_offset"] += 1
            with self.assertRaisesRegex(ValueError, "source delta overlaps"):
                fixtures._retained_delta(before, overlap)

    def test_real_historical_fixture_keeps_scope_and_detects_later_mutation(self):
        import os
        environment = dict(os.environ)
        aliases = {name: sys.modules.get(name) for name in fixtures.LOCAL_MODULES}
        fixture = fixtures.qualification_fixture(ROOT, 18)
        self.assertEqual(dict(os.environ), environment)
        self.assertEqual({name: sys.modules.get(name) for name in fixtures.LOCAL_MODULES}, aliases)
        report, view = fixture["report"], fixture["root"]
        self.assertEqual(report["historical_base_commit"], fixtures.HISTORICAL_COMMIT)
        self.assertFalse((view / ".git").exists())
        self.assertFalse(report["source_view_is_git_commit"])
        self.assertFalse(report["prepared_source_views_were_published"])
        for field in ("current_publication_qualified", "whole_node_qualified"):
            self.assertFalse(report[field])
        for field in ("native_entries_executed", "node_processes", "cargo_processes"):
            self.assertEqual(report[field], 0)
        self.assertEqual([row["argv"][0] for row in report["commands"]], ["/usr/bin/ar", "/usr/bin/cc"])
        for row in report["commands"]:
            self.assertFalse(row["native_output_executed"])
        for name, pin in fixture["helpers"]["qualification_common"].PARENT_RUNNER_PINS.items():
            self.assertEqual([len((view / name).read_bytes()),
                              fixtures.identity((view / name).read_bytes())["sha256"]], list(pin))
        for name in (fixtures.STORE, fixtures.LIBRARY):
            selected = (view / name).read_bytes()
            delta = report["complete_consumer_projections"][name]["complete_source_delta"]
            ancestor = fixtures._retained_delta(selected, delta, False)
            self.assertEqual(fixtures._blob_identity(ancestor), report["historical_git_roster"][name]["git_blob"])
            self.assertEqual(fixtures._retained_delta(ancestor, delta), selected)
        self.assertTrue(fixture["verify_interval"]())
        extra = view / "unbound-fixture-input.rs"
        extra.write_bytes(b"unbound negative-control input")
        with self.assertRaisesRegex(ValueError, "historical source roster changed"):
            fixture["verify_interval"]()
        extra.unlink()
        self.assertTrue(fixture["verify_interval"]())
        manifest = fixture["output"] / "publication/node_init_io_selfhost.manifest.json"
        manifest.write_bytes(manifest.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "artifact source interval changed"):
            fixture["verify_interval"]()
        fixtures._write_new(fixture["output"] / "controlled-mutation.json", fixtures._canonical({
            "purpose": "original source and artifact interval refusal regression",
            "unbound_source_refused": True, "changed_manifest_refused": True,
            "native_entries_executed": 0, "whole_node_qualified": False}))
