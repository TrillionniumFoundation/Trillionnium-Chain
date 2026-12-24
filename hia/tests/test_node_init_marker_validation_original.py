"""Pure source guards for the complete selected marker intake gate."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "_trnm_marker_validation_original",
    ROOT / "hia/platform/node_init_marker_validation_v1/store_original.py",
)
original = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(original)

class MarkerValidationOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = original.metadata()
        cls.store = (ROOT / original.STORE).read_bytes()
        cls.library = (ROOT / original.LIBRARY).read_bytes()

    def test_current_store_and_library_restore_whole_exact_parents(self):
        self.assertEqual(original.identity(original.recover_store(self.store)), self.meta["parent_store"])
        self.assertEqual(original.identity(original.recover_library(self.library)), self.meta["parent_library"])
        self.assertEqual(self.meta["parent_store"]["bytes"], 397038)
        self.assertEqual(self.meta["parent_store"]["sha256"],
                         "e329bb588b7b95c162fa58b501d2321ec96afa56647fcc6997ed6b61ca9d86a0")

    def test_current_binding_includes_real_bridge_kernel_and_harness(self):
        binding = original.current_binding(ROOT)
        self.assertTrue(binding["marker_validation_projection_applied"])
        self.assertEqual(binding["sources"], self.meta["required_sources"])
        for name in (
            "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_marker_validation.rs",
            "hia/platform/node_init_marker_validation_v1/validate.hepta",
            "hia/tests/rust_node_init_marker_validation_boundary.rs",
        ):
            self.assertIn(name, binding["sources"])

    def test_old_parent_cannot_impersonate_current_selected_source(self):
        parent = original.recover_store(self.store)
        with self.assertRaisesRegex(ValueError, "^current marker-validation store differs$"):
            original.recover_store(parent)
        parent_library = original.recover_library(self.library)
        with self.assertRaisesRegex(ValueError, "^current marker-validation library differs$"):
            original.recover_library(parent_library)

    def test_marker_and_context_regions_reject_byte_mutation(self):
        for key in ("marker", "caller"):
            region = original.region(self.meta["regions"][key], "current")
            self.assertEqual(self.store.count(region), 1)
            at = self.store.index(region) + len(region)//2
            changed = bytearray(self.store); changed[at] ^= 1
            with self.subTest(region=key):
                with self.assertRaisesRegex(ValueError, "^current marker-validation store differs$"):
                    original.recover_store(bytes(changed))

    def test_original_tests_and_plain_metadata_path_remain_protected(self):
        parent = original.recover_store(self.store)
        for token in (b"fn plain(path: &Path)", b"fn initialization_marker_preserves_exact_context_errors",
                      b"fn initialization_marker_recovery_and_cold_reopen_preserve_state"):
            self.assertEqual(self.store.count(token), 1)
            self.assertEqual(parent.count(token), 1)
            at = self.store.index(token)
            changed = self.store[:at] + b"X" + self.store[at+1:]
            with self.assertRaisesRegex(ValueError, "^current marker-validation store differs$"):
                original.recover_store(changed)

    def test_library_missing_or_duplicate_module_is_refused(self):
        addition = bytes.fromhex(self.meta["library_addition"]["hex"])
        self.assertEqual(self.library.count(addition), 1)
        for changed in (self.library.replace(addition,b"",1),
                        self.library.replace(addition,addition+addition,1)):
            with self.assertRaisesRegex(ValueError, "^current marker-validation library differs$"):
                original.recover_library(changed)

    def test_bound_source_mutation_is_refused_before_accepting_current_gate(self):
        with tempfile.TemporaryDirectory(prefix="marker-source-guard-") as temporary:
            root = Path(temporary)
            for name in self.meta["required_sources"]:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((ROOT / name).read_bytes())
            original.current_binding(root)
            name = "hia/platform/node_init_marker_validation_v1/validate.hepta"
            target = root / name
            target.write_bytes(target.read_bytes()+b"\n")
            with self.assertRaisesRegex(ValueError, "^marker-validation bound source differs: "):
                original.current_binding(root)

    def test_selected_gate_retains_io_order_and_test_only_original_reader(self):
        marker = original.region(self.meta["regions"]["marker"], "current")
        start = marker.index(b"fn validate_initialization_marker(")
        end = marker.index(b'#[cfg(any(not(feature = "hia-node-init-io-native"), test))]', start)
        selected = marker[start:end]
        tokens = (b".open(path)?", b"file.metadata()?", b"node_init_marker_validation::prepare(",
                  b"drop(file)", b"match result?.finish()?")
        positions = [selected.index(token) for token in tokens]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn(b".is_file()", selected)
        self.assertNotIn(b"== expected", selected)
        for name in (b"fn read_initialization_marker", b"fn bounded_initialization_marker_file_native"):
            token = b'#[cfg(all(feature = "hia-node-init-io-native", test))]\n' + name
            self.assertEqual(marker.count(token),1)
        caller = original.region(self.meta["regions"]["caller"], "current")
        self.assertEqual(caller.count(b"validate_initialization_marker(&marker, &expected)?;"),1)
        self.assertIn(b'#[cfg(not(feature = "hia-node-init-io-native"))]\n            ensure(',caller)
        self.assertIn(b'read_initialization_marker(&marker, expected.len())? == expected',caller)


    def test_prepared_state_cannot_compare_before_the_node_file_close(self):
        marker = original.region(self.meta["regions"]["marker"], "current")
        start = marker.index(b"fn validate_initialization_marker(")
        end = marker.index(b'#[cfg(any(not(feature = "hia-node-init-io-native"), test))]', start)
        selected = marker[start:end]
        self.assertEqual(selected.count(b"node_init_marker_validation::prepare("), 1)
        self.assertEqual(selected.count(b"drop(file);"), 1)
        self.assertEqual(selected.count(b"match result?.finish()?"), 1)
        self.assertLess(selected.index(b"node_init_marker_validation::prepare("), selected.index(b"drop(file);"))
        self.assertLess(selected.index(b"drop(file);"), selected.index(b"match result?.finish()?"))
        self.assertNotIn(b"node_init_marker_validation::validate(", selected)
        bridge = (ROOT / "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_marker_validation.rs").read_bytes()
        begin = bridge.index(b"pub fn prepare<'a>(")
        end = bridge.index(b"#[cfg(test)]", begin)
        prepare = bridge[begin:end]
        self.assertIn(b"file: &mut File,", prepare)
        self.assertIn(b"expected: &'a [u8],", prepare)
        self.assertIn(b") -> io::Result<MarkerRead<'a>>", prepare)
        self.assertEqual(prepare.count(b"initial(mode, links, expected.len())?"), 1)
        self.assertEqual(prepare.count(b"crate::node_init_io::read_prefix(file, limit)?"), 1)
        self.assertNotIn(b"finish(", prepare)
        self.assertNotIn(b"invoke(", prepare)
        self.assertIn(b"pub fn finish(self) -> io::Result<MarkerVerdict>", bridge)
        self.assertEqual(bridge.count(b"=> finish(mode, links, expected, &retained)?,"), 1)

if __name__ == "__main__":
    unittest.main()
