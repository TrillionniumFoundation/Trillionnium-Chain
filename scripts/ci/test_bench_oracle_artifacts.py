"""Regressions for real Cargo host/runtime duplication and exact oracle ownership."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest

from hia.tests.bench_oracle_artifacts import ORACLE_TARGET, oracle_artifacts


class BenchOracleArtifactTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="bench-oracle-artifacts-"))).resolve()
        self.anchor = self.root / "trillionnium"
        self.anchor.mkdir()
        self.target = self.root / "target"
        self.target.mkdir()
        self.rows, packages, edges, lock = [], [], [], []
        registry = "registry+https://github.com/rust-lang/crates.io-index"
        for name, version, source in (("sha2", "0.10.9", registry), ("sha2", "0.11.1", registry),
                                      ("clap", "4.6.7", registry), ("trnm-executor", "0.1.0", None),
                                      ("trnm-types", "0.1.0", None), ("trnm-bench", "0.1.0", None)):
            crate = name.replace("-", "_") if name != "trnm-bench" else name
            owner = (self.anchor / "crates" / name if source is None else
                     self.root / "registry" / (name + "-" + version))
            kind = "bin" if name == "trnm-bench" else "lib"
            package_id = source + "#" + name + "@" + version if source else "path+" + owner.as_uri() + "#" + version
            target = {"name": crate, "kind": [kind], "crate_types": [kind], "edition": "2021",
                      "src_path": str(owner / "src" / ("main.rs" if kind == "bin" else "lib.rs"))}
            package = {"id": package_id, "name": name, "version": version, "source": source,
                       "manifest_path": str(owner / "Cargo.toml"), "targets": [target]}
            packages.append(package)
            lock.append(f'[[package]]\nname = "{name}"\nversion = "{version}"\n'
                        + (f'source = "{source}"\n' if source else ""))
            if name == "trnm-bench":
                self.bench = package
                path = self.target / ORACLE_TARGET / "debug/trnm-bench"
            else:
                path = self.target / ORACLE_TARGET / "debug/deps" / f"lib{crate}-{'1' * 16}.rlib"
                if (name, version) != ("sha2", "0.11.1"):
                    edges.append({"name": crate, "pkg": package_id,
                                  "dep_kinds": [{"kind": None}] + ([{"kind": "build"}] if name == "sha2" else [])})
                else:
                    path = path.with_name(f"lib{crate}-{'3' * 16}.rlib")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((name + "-" + version).encode())
            row = {"reason": "compiler-artifact", "package_id": package_id,
                   "manifest_path": package["manifest_path"], "target": target,
                   "filenames": [str(path)], "executable": str(path) if kind == "bin" else None,
                   "profile": {"test": False, "debuginfo": 2, "opt_level": "0"},
                   "features": ["default", "std"] if name == "sha2" else []}
            self.rows.append(row)
            if (name, version) == ("sha2", "0.10.9"):
                self.sha2 = row
                host = self.target / "debug/deps" / f"libsha2-{'2' * 16}.rlib"
                host.parent.mkdir(parents=True)
                host.write_bytes(b"host build dependency")
                self.host = deepcopy(row)
                self.host["filenames"] = [str(host)]
                self.rows.append(self.host)
        (self.anchor / "Cargo.lock").write_text("version = 4\n" + "\n".join(lock))
        self.metadata = {"workspace_root": str(self.anchor), "packages": packages,
                         "resolve": {"nodes": [{"id": self.bench["id"], "deps": edges}]}}

    def resolve(self, rows=None, metadata=None):
        stream = "\n".join(json.dumps(r) for r in (self.rows if rows is None else rows)).encode()
        return oracle_artifacts(stream, self.target, self.anchor,
                                self.metadata if metadata is None else metadata)

    def test_same_package_features_and_profile_in_host_and_target_choose_only_target(self):
        cli, deps, record = self.resolve()
        self.assertEqual(cli, self.target / ORACLE_TARGET / "debug/trnm-bench")
        self.assertEqual(deps["sha2"], Path(self.sha2["filenames"][0]))
        self.assertEqual(record["host"]["sha2"]["package_id"], record["target"]["sha2"]["package_id"])
        self.assertEqual(record["host"]["sha2"]["features"], record["target"]["sha2"]["features"])
        self.assertEqual(record["host"]["sha2"]["profile"], record["target"]["sha2"]["profile"])
        self.assertNotEqual(record["host"]["sha2"]["sha256"], record["target"]["sha2"]["sha256"])

    def test_multiple_runtime_variants_remain_ambiguous(self):
        duplicate = deepcopy(self.sha2)
        path = Path(duplicate["filenames"][0]).with_name("libsha2-" + "4" * 16 + ".rlib")
        path.write_bytes(b"another runtime library")
        duplicate["filenames"] = [str(path)]
        with self.assertRaisesRegex(ValueError, "Duplicate.*one domain"):
            self.resolve([*self.rows, duplicate])

    def test_duplicate_host_or_cli_rows_are_rejected(self):
        for row in (self.host, self.rows[-1]):
            with self.subTest(target=row["target"]["name"]), self.assertRaises(ValueError):
                self.resolve([*self.rows, row])

    def test_cargo_cli_hardlink_does_not_create_a_second_runtime_library(self):
        cli = self.target / ORACLE_TARGET / "debug/trnm-bench"
        os.link(cli, cli.parent / "deps" / ("trnm_bench-" + "6" * 16))
        self.assertEqual(self.resolve()[0], cli)

    def test_transitive_version_cannot_supply_missing_direct_dependency(self):
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            self.resolve([row for row in self.rows if row is not self.sha2])

    def test_wrong_package_source_and_version_cannot_replace_direct_dependency(self):
        for package_id in (self.sha2["package_id"].replace("github.com", "unowned.invalid"),
                           self.sha2["package_id"].replace("0.10.9", "0.10.8")):
            rows = deepcopy(self.rows)
            rows[0]["package_id"] = package_id
            with self.subTest(package_id=package_id), self.assertRaisesRegex(ValueError, "Unknown"):
                self.resolve(rows)

    def test_changed_metadata_version_or_workspace_owner_is_rejected(self):
        for mode in ("version", "owner", "workspace"):
            metadata = deepcopy(self.metadata)
            if mode == "version":
                metadata["packages"][0]["version"] = "0.10.8"
            elif mode == "owner":
                metadata["packages"][-2]["manifest_path"] = str(self.root / "other/Cargo.toml")
            else:
                metadata["workspace_root"] = str(self.root)
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.resolve(metadata=metadata)

    def test_library_target_source_kind_and_manifest_bind_to_metadata(self):
        for field in ("src_path", "kind", "manifest_path"):
            rows = deepcopy(self.rows)
            if field == "manifest_path":
                rows[0][field] = str(self.root / "other/Cargo.toml")
            else:
                rows[0]["target"][field] = ["bin"] if field == "kind" else str(self.root / "other.rs")
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.resolve(rows)

    def test_unexpected_host_library_cannot_be_ignored(self):
        row = deepcopy(next(r for r in self.rows if r["target"]["name"] == "clap"))
        path = self.target / "debug/deps" / ("libclap-" + "5" * 16 + ".rlib")
        path.write_bytes(b"unrequested host clap")
        row["filenames"] = [str(path)]
        with self.assertRaisesRegex(ValueError, "Unexpected.*host"):
            self.resolve([*self.rows, row])

    def test_library_outside_target_domain_is_rejected(self):
        rows = deepcopy(self.rows)
        outside = self.root / Path(rows[0]["filenames"][0]).name
        outside.write_bytes(b"outside")
        rows[0]["filenames"] = [str(outside)]
        with self.assertRaisesRegex(ValueError, "domain"):
            self.resolve(rows)

    def test_symlink_and_hardlink_artifacts_are_rejected(self):
        path = Path(self.sha2["filenames"][0])
        saved = self.root / "saved.rlib"
        path.rename(saved)
        for link in (lambda: path.symlink_to(saved), lambda: os.link(saved, path)):
            link()
            try:
                with self.assertRaises(ValueError):
                    self.resolve()
            finally:
                path.unlink()

    def test_missing_build_dependency_and_multiple_rlibs_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            self.resolve([row for row in self.rows if row is not self.host])
        rows = deepcopy(self.rows)
        rows[0]["filenames"].append(rows[0]["filenames"][0])
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            self.resolve(rows)

    def test_cli_requires_exact_package_and_target_path(self):
        for field in ("package_id", "executable"):
            rows = deepcopy(self.rows)
            rows[-1][field] = "unowned" if field == "package_id" else str(self.target / "debug/trnm-bench")
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.resolve(rows)


if __name__ == "__main__":
    unittest.main()
