"""Pure source/inverse controls; no Node, Cargo, native execution or work research."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "hia/platform/node_directory_sync_v1/active_read_epoch_original.py"


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


EPOCH = module(ADAPTER, "_review_active_epoch_original")
DIRECTORY = module(ROOT / "hia/platform/node_directory_sync_v1/store_original.py",
                   "_review_directory_original")
CLEANUP = module(ROOT / "hia/platform/node_init_cleanup_v1/store_original.py",
                 "_review_cleanup_original")


class ActiveReadEpochOriginalTests(unittest.TestCase):
    def setUp(self):
        self.raw = (ROOT / "trillionnium/crates/trnm-pon-node/src/store.rs").read_bytes()

    def test_exact_outer_inverse_preserves_all_historical_source_layers(self):
        EPOCH.verify_historical_sources(ROOT)
        directory_source = EPOCH.recover_store(self.raw)
        self.assertEqual(EPOCH.identity(directory_source), DIRECTORY.SELECTED)
        cleanup_source = DIRECTORY.recover_store(directory_source)
        self.assertEqual(CLEANUP.identity(cleanup_source), CLEANUP.SELECTED)
        self.assertEqual(CLEANUP.identity(CLEANUP.recover_store(cleanup_source)), CLEANUP.PARENT)
        # A fresh Python process imports the unchanged cleanup reader with its
        # own real helper modules. No validator/function/constant is replaced.
        code = """import json,sys
from pathlib import Path
root=Path(sys.argv[1]); folder=root/'hia/platform/node_init_cleanup_v1'
sys.path.insert(0,str(folder))
import qualification_common as common
raw=common.recover_original_store(sys.stdin.buffer.read(),json.loads((folder/'store_inverse.json').read_bytes()))
print(json.dumps(common.identity(raw)))
"""
        result = subprocess.run([sys.executable, "-B", "-c", code, str(ROOT)],
            input=cleanup_source, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertEqual(json.loads(result.stdout), {"bytes": 394623,
            "sha256": "9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820"})

    def test_changed_outer_source_either_new_region_and_historical_tests_refuse(self):
        offsets = [0, len(self.raw) - 1, self.raw.index(b"mod init_marker_tests {") + 100]
        for region in EPOCH.contract()["regions"]:
            after = bytes.fromhex(region["after_hex"])
            offsets.extend((self.raw.index(after), self.raw.index(after) + len(after) // 2))
        for offset in offsets:
            changed = bytearray(self.raw)
            changed[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaisesRegex(ValueError,
                    "^Current active read epoch store identity differs$"):
                EPOCH.recover_store(bytes(changed))

    def test_predecessor_partial_inverse_duplicate_and_extra_bytes_refuse(self):
        info = EPOCH.contract()
        region = info["regions"][0]
        before, after = bytes.fromhex(region["before_hex"]), bytes.fromhex(region["after_hex"])
        for raw in (EPOCH.recover_store(self.raw), self.raw.replace(after, before, 1),
                    self.raw + after, self.raw + b"\n"):
            with self.assertRaisesRegex(ValueError, "^Current active read epoch store identity differs$"):
                EPOCH.recover_store(raw)

    def test_inverse_contract_mutation_refuses_and_all_acceptance_flags_stay_false(self):
        self.assertEqual(EPOCH.contract()["scope"], {"source_recovery_only": True,
            "native_executed": False, "whole_node_qualified": False, "production_activation": False})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / ADAPTER.name).write_bytes(ADAPTER.read_bytes())
            raw = bytearray(ADAPTER.with_name("active_read_epoch_inverse.json").read_bytes())
            raw[-2] ^= 1
            (path / "active_read_epoch_inverse.json").write_bytes(raw)
            changed = module(path / ADAPTER.name, "_review_changed_epoch_inverse")
            with self.assertRaisesRegex(ValueError, "^Active read epoch inverse contract identity differs$"):
                changed.recover_store(self.raw)


if __name__ == "__main__":
    unittest.main()
