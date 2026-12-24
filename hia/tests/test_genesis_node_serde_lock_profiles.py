"""Exact ordinary original Node/Genesis dependency-profile selection controls."""
import copy
import unittest

from .test_execution_serde_lock_profiles import exact_test_locks
from hia.platform.execution_state import rust_oracle as state
from hia.platform.genesis_store import rust_oracle as genesis
from hia.platform.typed_store import rust_oracle as typed
from hia.platform.continuity_store import rust_oracle as continuity
from hia.platform.transport_request import rust_oracle as transport

ORACLES = (typed, continuity, transport)


def artifact_for(package):
    # Synthetic compiler event shape only, never an original execution receipt.
    return {"package_id": package["source"] + "#serde_json@" + package["version"],
            "target": {"name": "serde_json", "kind": ["lib"]},
            "features": ["default", "std"]}


class ExactGenesisNodeSerdeLockProfiles(unittest.TestCase):
    def test_genesis_profiles_match_shared_execution_profiles(self):
        for raw in exact_test_locks():
            self.assertEqual(genesis.locked_serde_profile(raw), state.locked_serde_profile(raw))

    def test_each_node_oracle_selects_only_exact_profile_library(self):
        old, new = exact_test_locks()
        for raw, other in ((old, new), (new, old)):
            role, package = genesis.locked_serde_profile(raw)
            event = artifact_for(package)
            for owner in ORACLES:
                with self.subTest(owner=owner.__name__, role=role):
                    self.assertEqual(owner.verify_locked_serde_library(event, raw), role)
                    for invalid in (raw + b"\n", other):
                        with self.assertRaises(ValueError):
                            owner.verify_locked_serde_library(event, invalid)
                    for field, value in (("package_id", "registry+https://wrong.invalid#serde_json@" + package["version"]),
                                         ("features", ["default", "std", "arbitrary_precision"]),
                                         ("target", {"name": "serde_json", "kind": ["custom-build"]})):
                        changed = copy.deepcopy(event)
                        changed[field] = value
                        with self.assertRaises(ValueError):
                            owner.verify_locked_serde_library(changed, raw)


if __name__ == "__main__":
    unittest.main()
