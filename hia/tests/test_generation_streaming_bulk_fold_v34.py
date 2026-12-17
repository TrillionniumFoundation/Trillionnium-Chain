"""Negative source-admission controls for the separately named native V34 fold."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
PROFILE = "hia/platform/generation_streaming_bulk_fold_v34"
COPY = "hia/platform/checked_bulk_copy_v34"
ORIGINAL = "hia/platform/generation_streaming_prepare_v32/fold.hepta"
INPUTS = (
    PROFILE + "/build_static.py", PROFILE + "/fold.hepta",
    PROFILE + "/component-fragment.json", PROFILE + "/derivation.json",
    PROFILE + "/authoring/generate.py", COPY + "/copy.hepta",
    COPY + "/authoring/generate.py", ORIGINAL, "hia/components.json",
    "hia/src/control_plane/core.hepta",
    "hia/platform/generation_streaming_prepare_v32/authoring/unique_ssa.py",
)


class BulkFoldSourceAdmission(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="trnm-v34-source-control-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        for name in INPUTS:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        path = self.root / PROFILE / "build_static.py"
        spec = importlib.util.spec_from_file_location("v34_source_control_producer", path)
        self.producer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.producer)

    def admit(self):
        return self.producer.admit(self.root)

    def change(self, name):
        path = self.root / name
        path.write_bytes(path.read_bytes() + b"\n")

    def test_exact_source_and_registered_imports_are_admitted(self):
        self.assertEqual(len(self.admit()), len(INPUTS))

    def test_json_object_key_order_does_not_change_exact_derivation(self):
        path = self.root / "hia/components.json"
        value = json.loads(path.read_bytes())
        original = value["includes"][ORIGINAL.removeprefix("hia/")]
        value["includes"][ORIGINAL.removeprefix("hia/")] = [dict(reversed(list(row.items()))) for row in original]
        path.write_text(json.dumps(value, sort_keys=True) + "\n")
        self.assertEqual(len(self.admit()), len(INPUTS))

    def test_changed_original_fold_is_rejected(self):
        self.change(ORIGINAL)
        with self.assertRaisesRegex(ValueError, "published fold"):
            self.admit()

    def test_changed_original_import_selection_is_rejected(self):
        path = self.root / "hia/components.json"
        value = json.loads(path.read_bytes())
        value["includes"][ORIGINAL.removeprefix("hia/")][0]["functions"].reverse()
        path.write_text(json.dumps(value) + "\n")
        with self.assertRaisesRegex(ValueError, "published fold"):
            self.admit()

    def test_changed_checked_copy_is_rejected(self):
        self.change(COPY + "/copy.hepta")
        with self.assertRaisesRegex(ValueError, "checked-copy source"):
            self.admit()

    def test_changed_original_scalar_loop_is_rejected(self):
        self.change("hia/src/control_plane/core.hepta")
        with self.assertRaisesRegex(ValueError, "Pinned copy or SSA"):
            self.admit()

    def test_changed_pinned_authoring_helper_is_rejected(self):
        self.change("hia/platform/generation_streaming_prepare_v32/authoring/unique_ssa.py")
        with self.assertRaisesRegex(ValueError, "Pinned copy or SSA"):
            self.admit()

    def test_changed_new_fold_is_rejected(self):
        self.change(PROFILE + "/fold.hepta")
        with self.assertRaisesRegex(ValueError, "fold differs from its pinned derivation"):
            self.admit()

    def test_forged_derivation_claim_is_rejected(self):
        path = self.root / PROFILE / "derivation.json"
        value = json.loads(path.read_bytes())
        value["public_node_qualified"] = True
        path.write_text(json.dumps(value, indent=2) + "\n")
        with self.assertRaisesRegex(ValueError, "pinned derivation: derivation.json"):
            self.admit()

    def test_changed_component_fragment_is_rejected(self):
        path = self.root / PROFILE / "component-fragment.json"
        value = json.loads(path.read_bytes())
        value[(PROFILE + "/fold.hepta").removeprefix("hia/")][-1]["functions"].pop()
        path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
        with self.assertRaisesRegex(ValueError, "pinned derivation: component-fragment.json"):
            self.admit()

    def test_changed_registered_current_composition_is_rejected(self):
        path = self.root / "hia/components.json"
        value = json.loads(path.read_bytes())
        value["includes"][(PROFILE + "/fold.hepta").removeprefix("hia/")][-1]["functions"].pop()
        path.write_text(json.dumps(value) + "\n")
        with self.assertRaisesRegex(ValueError, "registered V34 component composition"):
            self.admit()

    def test_same_bytes_through_a_source_symlink_are_rejected(self):
        path = self.root / COPY / "copy.hepta"
        alternate = self.root / "same-copy.hepta"
        path.rename(alternate)
        path.symlink_to(alternate)
        with self.assertRaisesRegex(ValueError, "ordinary source file"):
            self.admit()

    def test_producer_from_a_different_root_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "selected repository root"):
            self.producer.admit(ROOT)


if __name__ == "__main__":
    unittest.main()
