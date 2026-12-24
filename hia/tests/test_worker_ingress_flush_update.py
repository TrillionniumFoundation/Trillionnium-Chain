"""Real original-operation comparisons and independent source refusals."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from hia.platform.worker_ingress_flush_update import build, contract, qualify


class WorkerIngressFlushUpdate(unittest.TestCase):
    def test_complete_original_operation_and_capacity_boundaries(self):
        configured = os.environ.get("TRNM_INGRESS_FLUSH_UPDATE_EVIDENCE")
        if configured:
            output = Path(configured)
        else:
            temporary = tempfile.TemporaryDirectory(prefix="trnm-ingress-update-")
            self.addCleanup(temporary.cleanup)
            output = Path(temporary.name) / "evidence"
        result = qualify.qualify(output)
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["large_64mib_gate_executed"])
        self.assertTrue(result["original_built_in_same_gate"])

    def test_changed_or_aliased_authoring_is_refused(self):
        contract.verify_authored(build.HERE / "update.hepta", build.HERE / "authoring/receipt.json")
        with tempfile.TemporaryDirectory(prefix="trnm-ingress-source-controls-") as temporary:
            directory = Path(temporary)
            source, receipt = directory / "source.hepta", directory / "receipt.json"
            original = (build.HERE / "update.hepta").read_bytes()
            provenance = (build.HERE / "authoring/receipt.json").read_bytes()
            source.write_bytes(original); receipt.write_bytes(provenance)
            contract.verify_authored(source, receipt)
            source.write_bytes(original + b"\n")
            with self.assertRaisesRegex(ValueError, "provenance differs"):
                contract.verify_authored(source, receipt)
            source.write_bytes(original)
            changed = json.loads(provenance); changed["source_sha256"] = "0" * 64
            receipt.write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError, "provenance differs"):
                contract.verify_authored(source, receipt)
            receipt.write_bytes(provenance)
            linked = directory / "linked.hepta"; linked.symlink_to(source)
            with self.assertRaisesRegex(ValueError, "aliased"):
                contract.verify_authored(linked, receipt)
            alias = directory / "hardlinked.hepta"; os.link(source, alias)
            with self.assertRaisesRegex(ValueError, "aliased"):
                contract.verify_authored(source, receipt)


if __name__ == "__main__":
    unittest.main()
