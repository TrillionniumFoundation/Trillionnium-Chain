"""Offline structural checks. Native results still require the pinned checkouts."""
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import public_bridge_chain as bridge
from public_bridge_candidate import HERE, PROFILE
from public_bridge_chain_report import suite


class BridgeChain(unittest.TestCase):
    def test_only_selected_cell_sources_can_change(self):
        expected = json.loads((HERE/"public_bridge_chain_results.json").read_bytes())
        self.assertEqual(expected["chain_main"],bridge.MAIN)
        self.assertEqual(expected["bridge_candidate_lock"],bridge.LOCK)
        self.assertEqual(sha256((HERE/"public_bridge_chain.lock").read_bytes()).hexdigest(),bridge.LOCK)
        self.assertEqual(len(expected["changed"]),33)
        for path in expected["changed"]:
            self.assertTrue(path==bridge.CELL+".rs" or any(
                path==f"{bridge.CELL}/{name}.rs" or path.startswith(f"{bridge.CELL}/{name}/")
                for name in bridge.MODULES))
        self.assertEqual(len(expected["observed"]["unchanged_main_missing"]),8)
        self.assertEqual(expected["observed"]["bridge_passed"],24)

    def test_overlay_rejects_out_of_scope_or_non_rust_files(self):
        for key in ("trillionnium/Cargo.toml",PROFILE+"/Cargo.lock",
                    bridge.CELL+"/bep52_peer/README.md", bridge.CELL+"/bep52_peer_extra.rs"):
            with self.assertRaises(ValueError):
                bridge.overlay({}, {key:b"placeholder"})

    def test_write_is_create_only_and_check_rejects_drift(self):
        with TemporaryDirectory() as temporary:
            folder = Path(temporary)/"profile"
            files = {"base":{"source/one":b"x"}}
            bridge.materialize(folder,files)
            bridge.verify_tree(folder,files)
            with self.assertRaises(FileExistsError):
                bridge.materialize(folder,files)
            (folder/"base/source/extra").write_bytes(b"y")
            with self.assertRaises(ValueError):
                bridge.verify_tree(folder,files)

    def test_counts_preserve_failures_and_should_panic(self):
        with TemporaryDirectory() as temporary:
            path=Path(temporary)/"fixture.log"
            data=("test x - should panic ... ok\ntest y ... FAILED\n"
                  "test result: FAILED. 1 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out;\n")
            path.write_text(data)
            self.assertEqual(suite(path,2)["failed"],["y"])
            path.write_text(data.replace("1 failed","0 failed"))
            with self.assertRaises(ValueError):
                suite(path,2)

    def test_same_complete_tests_with_each_toolchain(self):
        data=json.loads((HERE/"public_bridge_chain_tests.json").read_bytes())
        for name in ("195","196","196-serial"):
            self.assertEqual(data[name]["test_names"],data["195"]["test_names"])
            self.assertEqual(data[name]["passed"]+len(data[name]["failed"]),1024)
        self.assertEqual(len(data["two_focused_196"]),5)


if __name__=="__main__":
    unittest.main()
