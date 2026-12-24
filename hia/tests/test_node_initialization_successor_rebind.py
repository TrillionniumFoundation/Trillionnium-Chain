"""Fail-closed controls of the actual-parent dual publication successor."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from hia.platform.node_initialization_successor_v1 import rebind as r


def raw(value):
    return json.dumps(value, sort_keys=True).encode()


def sample_registry():
    return {"schema": "v2", "native_foundations": [{"id": "old", "data": "exact"}],
            "whole_chain_native": False}


def sample_review():
    return {"schema": r.REVIEW_SCHEMA, "base_commit": r.PARENT,
            "modified": {r.REGISTRY: {"before": r.identity(b"a"), "after": r.identity(b"b")}},
            "added": {r.SELF: r.identity(b"source")}}


class SuccessorRebindControls(unittest.TestCase):
    def test_registry_only_additive(self):
        old = sample_registry()
        new = sample_registry()
        new["native_foundations"].append(
            {"id": "new", "node_integration_complete": False, "retirement_accepted": False})
        r.validate_registry(raw(old), raw(new))
        for invalid in [
            {"schema": "v2", "native_foundations": [], "whole_chain_native": False},
            dict(new, whole_chain_native=True),
            dict(new, native_foundations=[{"id": "old", "data": "changed"}, new["native_foundations"][1]]),
            dict(new, native_foundations=[old["native_foundations"][0],
                                         dict(new["native_foundations"][1], retirement_accepted=True)]),
            dict(new, native_foundations=[old["native_foundations"][0],
                                         dict(new["native_foundations"][1], id="old")]),
        ]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                r.validate_registry(raw(old), raw(invalid))

    def test_reviewed_contract_hash_and_scope(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "review.json"
            def check(value, digest=None):
                data = raw(value)
                path.write_bytes(data)
                return r.review_contract(path, digest or hashlib.sha256(data).hexdigest())
            check(sample_review())
            with self.assertRaises(ValueError):
                check(sample_review(), "0" * 64)
            for path_name in ["trillionnium/crates/trnm-pon-node/src/store.rs",
                              "hia/components.json", "hia/tools/toolchain.py",
                              "config/hia-migration-v1.json", "scripts/project-preflight.sh",
                              "hia/platform/node_initialization_current_v1/merged_projection.py"]:
                value = sample_review()
                value["modified"][path_name] = {"before": r.identity(b"a"), "after": r.identity(b"b")}
                with self.subTest(path=path_name), self.assertRaises(ValueError):
                    check(value)
            for path_name in ["config/pon/pq-cross-branch-corpus-v1.json",
                              "scripts/ci/test_worker.py", "hia/tools/check_migration.py"]:
                value = sample_review()
                value["modified"][path_name] = {"before": r.identity(b"a"), "after": r.identity(b"b")}
                check(value)
            value = sample_review()
            value["added"][r.prior.GENERATED[0]] = r.identity(b"cycle")
            with self.assertRaises(ValueError):
                check(value)


if __name__ == "__main__":
    unittest.main()
