'Current-route source controls with explicit retained historical workflow scope.\n\nNative input/refusal controls are unchanged. Only the archived original\nworkflow read uses the versioned historical path; current adapter and\nworkflow obligations are independently checked by V42 source controls.'
from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

CI_ROOT = Path(__file__).resolve().parent
if str(CI_ROOT) not in sys.path:
    sys.path.insert(0, str(CI_ROOT))
import hia_original_observer_inputs_v33 as adapter

if adapter.CI_ROOT != CI_ROOT:
    raise RuntimeError("Observer source controls imported another adapter")


class OriginalObserverInputControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="trnm-original-observer-inputs-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve(strict=True)
        self.reference = self.base / "reference"
        self.original = self.base / "observation"
        self.harness = self.original / "observer"
        self.target = self.original / "target"
        self.home = self.base / "cargo-home"
        self.registry = self.home / "registry/src/index.crates.io-1949cf8c6b5b557f/serde_json-1.0.149"
        self.source_names = (
            "trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs",
            "trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2/recovery_checkpoint_v3.rs",
            "trillionnium/crates/trnm-service-settlement/src/native_budget.rs",
        )
        self.extra_name = "formal/observer-control.json"
        for name in self.source_names:
            self.write(self.reference / name, b"// temporary Git source control\n")
        self.write(self.reference / self.extra_name, b'{"control":true}\n')
        self.write(self.harness / "src/main.rs", b"fn main() {}\n")
        self.write(self.harness / "Cargo.lock", b"version = 4\n")
        self.write(self.registry / "src/lib.rs", b"// admitted registry control\n")
        self.write(self.registry / "Cargo.toml", b'[package]\nname = "serde_json"\nversion = "1.0.149"\n')
        self.generated = self.target / "debug/build/control/out/bindings.rs"
        self.write(self.generated, b"// generated build output control\n")
        self.service = self.reference / "trillionnium/crates/trnm-service-settlement"
        self.write(self.service / "Cargo.toml", b'[package]\nname = "trnm-service-settlement"\nversion = "0.1.0"\n')
        self.manifest = {
            "package": {"name": "trnm-v33-original-observer", "version": "0.0.0", "edition": "2021", "publish": False},
            "workspace": {},
            "dependencies": {
                "trnm-service-settlement": {"path": str(self.service), "default-features": False},
                "rusqlite": {"version": "=0.41.1", "features": ["bundled", "fallible_uint"]},
                "serde_json": "=1.0.149", "sha2": "=0.10.9"},
        }
        self.manifest_text = ('[package]\nname = "trnm-v33-original-observer"\nversion = "0.0.0"\n'
                              'edition = "2021"\npublish = false\n[workspace]\n[dependencies]\n'
                              'trnm-service-settlement = { path = ' + json.dumps(str(self.service))
                              + ', default-features = false }\n'
                              'rusqlite = { version = "=0.41.1", features = ["bundled", "fallible_uint"] }\n'
                              'serde_json = "=1.0.149"\nsha2 = "=0.10.9"\n')
        self.write(self.harness / "Cargo.toml", self.manifest_text.encode())
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                    "HOME": str(self.base), "CARGO_HOME": str(self.home),
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                    "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_REPLACE_OBJECTS": "1"}
        self.git = shutil.which("git", path=self.env["PATH"])
        self.assertIsNotNone(self.git)
        for args in (("init", "-q"), ("config", "user.name", "Observer input controls"),
                     ("config", "user.email", "observer-controls@example.invalid"),
                     ("add", "."), ("commit", "-q", "-m", "Temporary dep-info fixture")):
            self.command(*args)
        self.head = self.command("rev-parse", "HEAD").decode().strip()
        self.reader = adapter.original_reader()
        self.graph = {"registry_roots": {str(self.registry): {}}}
        self.dep = self.target / "debug/deps/observer.d"
        self.tokens = ["src/main.rs", *(str(self.reference / name) for name in self.source_names),
                       str(self.reference / self.extra_name), str(self.registry / "src/lib.rs"), str(self.generated)]
        self.write_dep(self.tokens)
        self.outer = {"sources": {name: adapter.source_file(self.reference / name) for name in self.source_names}}
        self.extra = {self.extra_name: adapter.source_file(self.reference / self.extra_name)}

    @staticmethod
    def write(path, raw):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)

    def command(self, *args):
        result = subprocess.run([self.git, "-C", str(self.reference), *args], env=self.env,
                                capture_output=True, timeout=30, check=True)
        return result.stdout

    def write_dep(self, tokens):
        self.write(self.dep, (str(self.dep) + ": " + " ".join(tokens) + "\n"
                             + str(self.harness / "src/main.rs") + ":\n").encode())

    def compiled(self):
        return self.reader.dep_info(self.original, self.reference, self.graph, self.head, self.env)

    def bind(self, compiled=None):
        return adapter.bind_compiled(self.reference, self.original,
                                     self.compiled() if compiled is None else compiled,
                                     self.outer, self.extra)

    def metadata_fixture(self):
        source = "registry+https://github.com/rust-lang/crates.io-index"
        observer, service, registry = "observer", "service", "registry"
        rows = [
            {"id": observer, "name": "trnm-v33-original-observer", "version": "0.0.0", "source": None,
             "manifest_path": str(self.harness / "Cargo.toml"),
             "targets": [{"kind": ["bin"], "name": "trnm-v33-original-observer",
                          "src_path": str(self.harness / "src/main.rs")}]},
            {"id": service, "name": "trnm-service-settlement", "version": "0.1.0", "source": None,
             "manifest_path": str(self.service / "Cargo.toml")},
            {"id": registry, "name": "serde_json", "version": "1.0.149", "source": source,
             "manifest_path": str(self.registry / "Cargo.toml")},
        ]
        locked = [{"name": row["name"], "version": row["version"],
                   **({"source": source, "checksum": "a" * 64} if row["source"] else {})} for row in rows]
        nodes = [{"id": row["id"], "features": [],
                  "dependencies": [service, registry] if row["id"] == observer else [],
                  "deps": [{"pkg": service}, {"pkg": registry}] if row["id"] == observer else []} for row in rows]
        metadata = {"packages": rows, "resolve": {"root": observer, "nodes": nodes},
                    "workspace_members": [observer], "workspace_default_members": [observer],
                    "workspace_root": str(self.harness), "target_directory": str(self.target)}
        return metadata, {"package": locked}, {"package": locked[1:]}

    def admit_metadata(self, metadata, generated, original):
        return self.reader.original_metadata(metadata, self.manifest, self.harness, self.reference,
                                             generated, original, self.home)

    def test_relative_main_uses_actual_observer_workspace_and_git_inputs(self):
        compiled = self.compiled()
        result, captured = self.bind(compiled)
        self.assertEqual(result["compilation_root"], str(self.harness))
        self.assertIn(str(self.harness / "src/main.rs"), captured)
        self.assertFalse((self.reference / "trillionnium/src/main.rs").exists())
        self.assertEqual(set(result["source_inputs"]), {*self.source_names, self.extra_name})
        self.assertEqual(result["extra_inputs"], [self.extra_name])

    def test_existing_shadow_main_never_changes_the_compilation_root(self):
        shadow = self.reference / "trillionnium/src/main.rs"
        self.write(shadow, (self.harness / "src/main.rs").read_bytes())
        _, captured = self.bind()
        self.assertNotIn(str(shadow), captured)

    def test_missing_real_main_is_not_replaced_by_existing_shadow(self):
        self.write(self.reference / "trillionnium/src/main.rs", b"fn main() {}\n")
        (self.harness / "src/main.rs").unlink()
        with self.assertRaises(FileNotFoundError):
            self.bind()

    def test_existing_relative_escape_is_rejected(self):
        self.write(self.base / "escape.rs", b"// outside all admitted roots\n")
        self.write_dep([*self.tokens, "../../escape.rs"])
        with self.assertRaisesRegex(ValueError, "unadmitted source path"):
            self.bind()

    def test_missing_relative_main_does_not_search_dependency_roots(self):
        self.write(self.registry / "src/main.rs", b"fn main() {}\n")
        (self.harness / "src/main.rs").unlink()
        with self.assertRaises(FileNotFoundError):
            self.bind()

    def test_absolute_untracked_reference_main_is_rejected(self):
        shadow = self.reference / "trillionnium/src/main.rs"
        self.write(shadow, b"fn main() {}\n")
        self.write_dep([*self.tokens, str(shadow)])
        with self.assertRaisesRegex(ValueError, "not tracked"):
            self.bind()

    def test_symlinked_main_is_rejected(self):
        main = self.harness / "src/main.rs"
        copy_path = self.base / "outside-main.rs"
        main.rename(copy_path)
        main.symlink_to(copy_path)
        with self.assertRaisesRegex(ValueError, "Symlinked"):
            self.bind()

    def test_symlinked_parent_is_rejected(self):
        source = self.harness / "src"
        outside = self.base / "outside-src"
        source.rename(outside)
        source.symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Noncanonical"):
            self.bind()

    def test_hardlinked_source_is_rejected(self):
        os.link(self.harness / "src/main.rs", self.base / "main-alias.rs")
        with self.assertRaisesRegex(ValueError, "Noncanonical"):
            self.bind()

    def test_changed_original_git_bytes_are_rejected_even_with_updated_outer_hash(self):
        path = self.reference / self.source_names[0]
        path.write_bytes(b"// changed original body\n")
        self.outer["sources"][self.source_names[0]] = adapter.source_file(path)
        with self.assertRaisesRegex(ValueError, "differ from Git"):
            self.bind()

    def test_outer_reference_cannot_omit_an_actual_git_source(self):
        del self.outer["sources"][self.source_names[0]]
        with self.assertRaisesRegex(ValueError, "outside the outer snapshot"):
            self.bind()

    def test_outer_include_cannot_omit_an_actual_git_source(self):
        self.extra.clear()
        with self.assertRaisesRegex(ValueError, "outside the outer snapshot"):
            self.bind()

    def test_outer_source_identity_change_is_rejected(self):
        self.outer["sources"][self.source_names[0]]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "differs from the outer snapshot"):
            self.bind()

    def test_conflicting_outer_source_and_extra_are_rejected(self):
        self.extra[self.source_names[0]] = {"bytes": 1, "sha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "Conflicting outer"):
            self.bind()

    def test_registry_source_change_during_retained_interval_is_rejected(self):
        compiled = self.compiled()
        (self.registry / "src/lib.rs").write_bytes(b"// changed after original admission\n")
        with self.assertRaisesRegex(ValueError, "compiled bytes changed"):
            self.bind(compiled)

    def test_generated_source_change_during_retained_interval_is_rejected(self):
        compiled = self.compiled()
        self.generated.write_bytes(b"// changed generated source\n")
        with self.assertRaisesRegex(ValueError, "compiled bytes changed"):
            self.bind(compiled)

    def test_changed_dep_info_is_rejected(self):
        compiled = self.compiled()
        self.dep.write_bytes(self.dep.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "dep-info changed"):
            self.bind(compiled)

    def test_added_dep_info_is_rejected(self):
        compiled = self.compiled()
        self.write(self.target / "debug/deps/extra.d", b"extra:\n")
        with self.assertRaisesRegex(ValueError, "roster changed"):
            self.bind(compiled)

    def test_missing_generated_main_admission_is_rejected(self):
        compiled = self.compiled()
        del compiled["compiled_inputs"][str(self.harness / "src/main.rs")]
        with self.assertRaisesRegex(ValueError, "one exact generated main"):
            self.bind(compiled)

    def test_actual_metadata_binds_the_one_observer_workspace(self):
        metadata, generated, original = self.metadata_fixture()
        graph, _ = self.admit_metadata(metadata, generated, original)
        self.assertEqual(set(graph["registry_roots"]), {str(self.registry)})

    def test_metadata_cannot_claim_the_reference_workspace_for_relative_main(self):
        metadata, generated, original = self.metadata_fixture()
        metadata["workspace_root"] = str(self.reference / "trillionnium")
        with self.assertRaisesRegex(ValueError, "workspace/features/target differ"):
            self.admit_metadata(metadata, generated, original)

    def test_metadata_cannot_substitute_a_shadow_main_target(self):
        metadata, generated, original = self.metadata_fixture()
        shadow = self.reference / "trillionnium/src/main.rs"
        self.write(shadow, b"fn main() {}\n")
        metadata["packages"][0]["targets"][0]["src_path"] = str(shadow)
        with self.assertRaisesRegex(ValueError, "alternative target"):
            self.admit_metadata(metadata, generated, original)

    def test_metadata_cannot_move_registry_sources_to_a_foreign_root(self):
        metadata, generated, original = self.metadata_fixture()
        foreign = self.base / "foreign-registry/serde_json-1.0.149/Cargo.toml"
        self.write(foreign, (self.registry / "Cargo.toml").read_bytes())
        metadata["packages"][2]["manifest_path"] = str(foreign)
        with self.assertRaisesRegex(ValueError, "outside the caller's admitted Cargo source tree"):
            self.admit_metadata(metadata, generated, original)

    def test_modified_manifest_is_rejected_even_if_its_claimed_hash_is_updated(self):
        self.write(self.harness / "Cargo.toml", (self.manifest_text + "[profile.dev]\nopt-level = 3\n").encode())
        receipt = {"schema": "trnm.generation-streaming-local-mutation-v33.original-execution.v1",
                   "status": "ORIGINAL_PUBLIC_METHODS_EXECUTED_NOT_COMPARED",
                   "manifest": adapter.source_file(self.harness / "Cargo.toml")}
        self.write(self.original / "result.json", json.dumps(receipt).encode())
        with self.assertRaisesRegex(ValueError, "Cargo manifest changed"):
            self.reader.admit_original(self.original,
                {"run_original": object(), "qualify_original": object()}, self.env)

    def test_both_public_runners_use_observer_admission_and_trigger_its_controls(self):
        for runner, workflow in (
            ("run_generation_streaming_local_mutation_v33.py", "generation-streaming-local-mutation-v33.yml"),
            ("run_generation_checked_bulk_consumer_v37.py", "generation-checked-bulk-consumer-v37.yml")):
            with self.subTest(runner=runner):
                source = (CI_ROOT / runner).read_text()
                tree = ast.parse(source)
                function = next(node for node in tree.body
                                if isinstance(node, ast.FunctionDef) and node.name == "run_original_observer")
                calls = [node for node in ast.walk(function) if isinstance(node, ast.Call)]
                self.assertFalse(any(isinstance(node.func, ast.Name) and node.func.id == "compiled_dependencies"
                                     for node in calls))
                routed = [node for node in calls if isinstance(node.func, ast.Attribute)
                          and node.func.attr == "admit_compiled_inputs"]
                self.assertEqual(len(routed), 1)
                self.assertEqual(ast.unparse(routed[0].args[-1]), "observer_env")
                for name in ("hia_original_observer_inputs_v33.py", "test_hia_original_observer_inputs_v33.py"):
                    self.assertIn('"scripts/ci/' + name + '"', source)
                    self.assertIn("      - scripts/ci/" + name + "\n",
                                  (adapter.ROOT / ".github/workflow-history/exact-source-v1" / workflow).read_text())
                self.assertIn('"original-observer-input-controls"', source)


if __name__ == "__main__":
    unittest.main()
