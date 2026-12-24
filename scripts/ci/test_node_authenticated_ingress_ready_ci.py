"""Strict current-ready staged routing and admission negative controls."""
from __future__ import annotations
import json
import re
import subprocess
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

from hia.platform.node_authenticated_ingress import qualify as legacy, ready_ci as current
from hia.platform.node_authenticated_ingress import ready_current_support as support


class ReadyIngressSuccessorTests(unittest.TestCase):
    def test_current_source_copy_requires_exact_four_embedded_root_files(self):
        roots = {"AGENTS.md", "PROJECT_BOUNDARY.json", "PROJECT_ID", "rust-toolchain.toml"}
        self.assertEqual(support.ROOT_SOURCE_FILES, roots)
        # Physical current inventory is the authority for the narrow root roster.
        inventory = (support.ROOT / legacy.EMBEDDED_INVENTORY).read_bytes()
        entries = re.findall(
            rb'\(\s*"([^"\\\r\n]+)"\s*,\s*include_bytes!\s*\(\s*concat!\s*\('
            rb'\s*env!\s*\(\s*"CARGO_MANIFEST_DIR"\s*\)\s*,\s*'
            rb'"/../../../([^"\\\r\n]+)"\s*\)\s*\)\s*,\s*\)', inventory)
        self.assertEqual(len(entries), len(re.findall(rb"\binclude_bytes!\s*\(", inventory)))
        self.assertTrue(all(label == path for label, path in entries))
        self.assertEqual({label.decode() for label, _ in entries if b"/" not in label}, roots)

        # Synthetic source-copy fixture, not a successful producer or runtime proof.
        # All exact required regular paths exist; unrelated tracked root paths
        # cannot enter the copy even though they have valid Git entries.
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp).resolve()
            repository = work / "repository"
            repository.mkdir()
            subprocess.run(["git", "init", "-q", str(repository)], check=True)
            required = roots | set(support.READY_FILES) | {
                support.READY_MANIFEST, support.CURRENT_QUALIFIER, support.CURRENT_SUPPORT,
                legacy.REFERENCE, legacy.INGRESS, "scripts/ci/native_all_features_profiles.sh",
                "trillionnium/Cargo.lock", "trillionnium/Cargo.toml",
            }
            unrelated = "OTHER_ROOT_FILE.md"
            for name in sorted(required | {unrelated}):
                path = repository / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(("source-copy-fixture " + name).encode())
            (repository / "AGENTS.md").chmod(0o640)
            subprocess.run(["git", "-C", str(repository), "add", "."], check=True)
            ready = {"source_inputs": {"rust-toolchain.toml": legacy.identity(
                (repository / "rust-toolchain.toml").read_bytes())}}
            target = work / "current"
            rows, missing = support.exact_current_copy(repository, target, ready)
            self.assertEqual(set(rows), required)
            self.assertFalse(missing)
            self.assertFalse((target / unrelated).exists())
            for name in roots:
                self.assertEqual(rows[name], legacy.identity((repository / name).read_bytes()))
                self.assertEqual((target / name).read_bytes(), (repository / name).read_bytes())
                self.assertEqual((target / name).stat().st_mode & 0o777,
                                 (repository / name).stat().st_mode & 0o777)
                source = repository / name
                original = source.read_bytes()
                source.unlink()
                try:
                    with self.assertRaisesRegex(ValueError, "missing required current source"):
                        support.exact_current_copy(repository, work / ("missing-" + name), ready)
                finally:
                    source.write_bytes(original)
            source = repository / "AGENTS.md"
            source.unlink()
            source.symlink_to(repository / unrelated)
            try:
                with self.assertRaisesRegex(ValueError, "nonregular current source"):
                    support.exact_current_copy(repository, work / "symlink", ready)
            finally:
                source.unlink()
            source.write_bytes(b"restored synthetic fixture")
            outside = {"source_inputs": {unrelated: legacy.identity((repository / unrelated).read_bytes())}}
            with self.assertRaisesRegex(ValueError, "current ready source closure not copied"):
                support.exact_current_copy(repository, work / "unapproved-root", outside)

    def test_scoped_native_compile_profiles_and_historical_lock_are_distinct(self):
        self.assertEqual(len(current.PROFILE_NAMES), 8)
        self.assertEqual(set(current.profile_map("native").values()), {"selfhost"})
        self.assertIn("TRNM_MEMPOOL_QOS_PROFILE", current.NATIVE_PROFILES)
        self.assertNotIn("TRNM_MARKET_REPUTATION_PROFILE", current.NATIVE_PROFILES)
        self.assertEqual(set(current.profile_map("default").values()), {None})
        self.assertEqual(set(current.profile_map("original").values()), {None})
        self.assertEqual(current.OLD_LOCK, {
            "bytes": 42397,
            "sha256": "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f",
        })
        q = current.Qualification.__new__(current.Qualification)
        q.env = {}
        observations = []
        def compile_probe(_, label, tree, features):
            observations.append((label, tree, features, q.env.copy()))
            return {"probe": True}
        with mock.patch.object(legacy.Qualification, "compile", compile_probe):
            q.compile("native", "current", ["--all-features"])
            self.assertEqual(q.env, {})
            q.compile("default", "current", [])
            q.compile("original", "original", [])
        self.assertEqual(observations[0][3], current.NATIVE_PROFILES)
        self.assertEqual(observations[1][3], {})
        self.assertEqual(observations[2][3], {})
        q.env[current.PROFILE_NAMES[0]] = "wrong"
        with mock.patch.object(legacy.Qualification, "compile") as called:
            with self.assertRaisesRegex(ValueError, "inherited selected"):
                q.compile("native", "current", ["--all-features"])
            called.assert_not_called()
        for profile in ("TRNM_MARKET_REPUTATION_PROFILE", "TRNM_REQUEST_STATUS_PROFILE", "TRNM_WORKER_JOURNAL_READ_FRAMING_PROFILE"):
            self.assertNotIn(profile, current.NATIVE_PROFILES)
            q.env[profile] = "stale"
            with mock.patch.object(legacy.Qualification, "compile") as called:
                with self.assertRaisesRegex(ValueError, "inherited selected"):
                    q.compile("native", "current", ["--all-features"])
                called.assert_not_called()

    def test_compare_requires_three_actual_distinct_bundles_and_no_compile_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "fresh"
            args = ["ready_ci", "--stage", "compare", "--output", str(out)]
            for extra in ([], ["--cargo-target", str(root / "cache")]):
                with mock.patch("sys.argv", args + extra), mock.patch.object(current, "compare") as compare:
                    with self.assertRaisesRegex(ValueError, "all three independent"):
                        current.main()
                    compare.assert_not_called()
            same = root / "same"
            same.mkdir()
            with self.assertRaisesRegex(ValueError, "three distinct"):
                current.compare(out, dict.fromkeys(("original", "default", "native"), same))
            self.assertFalse(out.exists())

    def test_producer_rejects_supplied_bundle_before_any_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "fresh"
            with mock.patch("sys.argv", ["ready_ci", "--stage", "native", "--output", str(out),
                                          "--original-bundle", str(Path(tmp) / "bundle")]):
                with mock.patch.object(current, "producer") as producer:
                    with self.assertRaisesRegex(ValueError, "cannot consume"):
                        current.main()
                    producer.assert_not_called()

    def test_legacy_producer_and_explicit_lock_or_ready_identity_substitution_refuse(self):
        owned = {legacy.INGRESS: {"bytes": 1, "sha256": "a"*64}}
        frozen = {"source_inputs": {legacy.INGRESS: {"git_blob": "b"*40}}}
        inputs = {legacy.INGRESS: {"bytes": 1, "sha256": "c"*64}}
        missing = ["hia/historical-missing"]
        locks = {"historical": current.OLD_LOCK, "current": {"bytes": 5, "sha256": "d"*64}}
        hooks = {"original": {}, "current": {}}
        ready = {"images": {"authenticated_request": {"ready": {"bytes": 1, "sha256": "e"*64}}}}
        source = {"schema": current.PRODUCER_SCHEMA, "status": "BUILT_RUNTIME_NOT_RUN",
                  "profile": "native", "baseline": legacy.BASELINE, "production_activation": False,
                  "source_inputs": owned, "current_source_inputs": inputs,
                  "sparse_omitted_paths": missing, "original": frozen, "reference_hooks": hooks,
                  "locked_graphs": locks, "historical_and_current_locks_equal": False,
                  "native_rebuild": ready}
        for key, value, error in (
            ("schema", "trnm.node-ingress-producer.v1", "wrong entry-ready producer"),
            ("source_inputs", {}, "same current candidate"),
            ("original", {}, "frozen/current source identities differ"),
            ("locked_graphs", {"historical": locks["current"], "current": locks["current"]},
             "substituted historical/current locked graph"),
            ("native_rebuild", {}, "ready native reconstruction differs"),
        ):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as tmp:
                bundle = Path(tmp)
                observed = dict(source)
                observed[key] = value
                legacy.write_json(bundle / "producer.json", observed)
                for i in range(4):
                    (bundle / str(i)).write_bytes(bytes([i]))
                files = {p.name: legacy.file_identity(p) for p in bundle.iterdir()}
                legacy.write_json(bundle / "bundle.json", {
                    "schema": "trnm.node-ingress-producer-bundle.v1", "profile": "native",
                    "baseline": legacy.BASELINE, "files": files,
                    "current_source_set_sha256": current.manifest_digest(inputs),
                })
                with mock.patch.object(current, "verify_ready_publication") as verified:
                    with self.assertRaisesRegex(ValueError,error):
                        current.admit_bundle(bundle,"native",None,ready,owned,frozen,inputs,
                                             missing,locks,hooks,support.ROOT)
                    verified.assert_not_called()

    def test_actual_current_ready_publication_rejects_changed_machine_byte(self):
        repository = support.ROOT
        ready = legacy.read_json(repository / support.READY_MANIFEST)
        self.assertEqual(ready["images"]["authenticated_request"]["ready"]["bytes"], 450181)
        with tempfile.TemporaryDirectory() as tmp:
            actual = Path(tmp)
            for name in support.NAMES:
                filename = name + "_ready_v1.elf"
                shutil.copyfile(repository / (support.NATIVE + filename), actual / filename)
            shutil.copyfile(repository / support.READY_MANIFEST, actual / "manifest.json")
            support.verify_ready_publication(repository, actual, ready)
            path = actual / "authenticated_request_ready_v1.elf"
            raw = path.read_bytes()
            path.write_bytes(raw[:-1] + bytes([raw[-1]^1]))
            with self.assertRaisesRegex(ValueError, "current ready machine publication differs"):
                support.verify_ready_publication(repository, actual, ready)


if __name__ == "__main__":
    unittest.main()
