"""Source, ownership and actual archive controls for the snapshot scalar callable."""
from pathlib import Path
import copy
import hashlib
import json
import shutil
import tempfile
import unittest
from unittest import mock

from hia.platform.oracle_snapshot_guards_callable_v1 import static_build as native
from hia.platform.oracle_snapshot_guards_consumer_v1 import publish


def clone_sources(root):
    for name in native.ROSTER:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(native.ROOT / name, target)
        target.chmod(0o644)


class OracleSnapshotCallableControls(unittest.TestCase):
    def test_exact_retained_guards_component_and_owner(self):
        captured = native.source_map()
        self.assertEqual(tuple(captured), native.ROSTER)
        self.assertEqual(native.original_declarations(), native.ORIGINAL_DECLARATIONS)
        self.assertEqual(native.registered_owner(native.ROOT)["sources"], [native.SOURCE])

    def test_hia_and_fixed_tools_are_pinned(self):
        for name in (native.SOURCE, "hia/tools/toolchain.py", "hia/toolchain.lock.json"):
            with self.subTest(path=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                clone_sources(root)
                target = root / name
                target.write_bytes(target.read_bytes() + b"\n")
                with self.assertRaisesRegex(ValueError, "input changed"):
                    native.source_map(root)

    def test_native_entry_requires_an_explicit_component_leaf(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            clone_sources(root)
            path = root / "hia/components.json"
            value = json.loads(path.read_bytes())
            value["includes"].pop(native.SOURCE.removeprefix("hia/"))
            raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
            path.write_bytes(raw)
            with mock.patch.dict(native.PINS, {"hia/components.json": hashlib.sha256(raw).hexdigest()}):
                with self.assertRaisesRegex(ValueError, "include roster"):
                    native.source_map(root)

    def test_migration_witnesses_and_flags_are_owner_bound(self):
        name = "config/hia-migration-additions-v2.json"
        original = json.loads((native.ROOT / name).read_bytes())
        for mutation in ("missing-owner", "missing-caller", "native-rust", "retirement", "activation"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                clone_sources(root)
                value = copy.deepcopy(original)
                row = next(item for item in value["native_foundations"]
                           if item["id"] == "oracle/snapshot-guards-callable-v1")
                if mutation == "missing-owner":
                    row["id"] = "oracle/unregistered-snapshot-owner"
                elif mutation == "missing-caller":
                    row["tests"].remove("trillionnium/crates/trnm-oracle/src/snapshot_hia.rs")
                elif mutation == "native-rust":
                    row["sources"] = ["trillionnium/crates/trnm-oracle/src/snapshot_hia.rs"]
                elif mutation == "retirement":
                    row["retirement_accepted"] = True
                else:
                    value["production_activation"] = True
                raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
                (root / name).write_bytes(raw)
                with mock.patch.dict(native.PINS, {name: hashlib.sha256(raw).hexdigest()}):
                    with self.assertRaisesRegex(ValueError, "owner|flags|roster"):
                        native.source_map(root)

    def test_original_guard_change_is_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            clone_sources(root)
            path = root / native.ORIGINAL
            raw = path.read_bytes()
            needle = b"now_ts_ms.saturating_sub(snapshot.snapshot_ts_ms)"
            self.assertEqual(raw.count(needle), 1)
            path.write_bytes(raw.replace(needle, b"now_ts_ms.wrapping_sub(snapshot.snapshot_ts_ms)", 1))
            with self.assertRaisesRegex(ValueError, "original snapshot declaration"):
                native.source_map(root)

    def test_symlink_and_multiple_link_source_are_refused(self):
        for alias in ("symlink", "hardlink"):
            with self.subTest(alias=alias), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                clone_sources(root)
                path = root / native.SOURCE
                other = root / "fixture-original.hepta"
                path.rename(other)
                if alias == "symlink":
                    path.symlink_to(other)
                else:
                    path.hardlink_to(other)
                with self.assertRaisesRegex(ValueError, "noncanonical|single regular"):
                    native.source_map(root)

    def test_archive_contains_exact_native_scalar_object(self):
        archive = bytes.fromhex((publish.ROOT / publish.NATIVE / publish.HEX).read_text())
        observed = publish.inspect_archive(archive)
        self.assertEqual(observed["archive"], publish.ARCHIVE)
        self.assertEqual(observed["text"], {
            "bytes": 3675,
            "sha256": "206f00d7950a7f3c9fde74ec301e7ad6dd9c9b6187b452cecf384d2d362dd1a3",
        })
        for changed in (b"?" + archive[1:], archive + archive,
                        archive.replace(native.SYMBOL.encode(), b"trnm_oracle_snapshot_guards_v2")):
            with self.subTest(size=len(changed)), self.assertRaises(ValueError):
                native.archive_object(changed)


if __name__ == "__main__":
    unittest.main()
