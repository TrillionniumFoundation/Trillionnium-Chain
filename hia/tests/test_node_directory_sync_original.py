"""Bind the real caller change to the complete immutable cleanup predecessor."""
import importlib.util
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[2]
def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    value=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value
CURRENT=module(ROOT/"hia/platform/node_directory_sync_v1/store_original.py","directory_sync_original")
PARENT=module(ROOT/"hia/platform/node_init_cleanup_v1/store_original.py","cleanup_original")
class NodeDirectorySyncOriginalTests(unittest.TestCase):
    def test_complete_inverse_retains_both_original_layers(self):
        raw=(ROOT/"trillionnium/crates/trnm-pon-node/src/store.rs").read_bytes()
        recovered=CURRENT.recover_store(raw)
        self.assertEqual(CURRENT.identity(recovered),PARENT.SELECTED)
        self.assertEqual(PARENT.identity(PARENT.recover_store(recovered)),PARENT.PARENT)
    def test_changed_prefix_selected_call_and_suffix_are_refused(self):
        raw=(ROOT/"trillionnium/crates/trnm-pon-node/src/store.rs").read_bytes()
        at=raw.index(b"trnm_sqlite_io_boundary::node_directory_sync::sync(path)")
        for offset in (0,at-1,at,at+32,len(raw)//2,len(raw)-1):
            changed=bytearray(raw);changed[offset]^=1
            with self.subTest(offset=offset),self.assertRaises(ValueError):
                CURRENT.recover_store(bytes(changed))
        with self.assertRaises(ValueError):
            CURRENT.recover_store(CURRENT.recover_store(raw))
if __name__=="__main__":
    unittest.main()
