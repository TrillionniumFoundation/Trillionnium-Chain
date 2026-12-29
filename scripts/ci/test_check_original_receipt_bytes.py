"""Custodian workflow checks with public projections and disposable fixtures."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import check_original_receipt_bytes as reader


def invoke(root):
    stream = StringIO()
    with patch.object(sys, "argv", ["check", "--snapshot", str(root)]), redirect_stdout(stream):
        code = reader.main()
    output = json.loads(stream.getvalue())
    for flag in ("production_activation", "independent_review", "original_qualification_granted"):
        if output[flag] is not False:
            raise AssertionError(flag)
    if str(root) in stream.getvalue():
        raise AssertionError("output contains a local path")
    return code, output


class CustodianTests(unittest.TestCase):
    def test_public_tree_and_empty_root(self):
        status, result = invoke(reader.public.ROOT)
        self.assertEqual((status, result["expected"], result["counts"]), (3, 48, {"public_copy": 48}))
        with tempfile.TemporaryDirectory() as tmp:
            code, report = invoke(tmp)
            self.assertEqual((code, report["counts"]), (3, {"absent": 48}))
        self.assertEqual(reader.public.status(reader.public.diagnose()), 3)

    def test_disposable_complete_and_partial(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "evidence").mkdir()
            pairs = {}
            for i in range(3):
                name = f"evidence/item-{i}"
                data = b"fixture" * (i + 1) * 100000
                (root / name).write_bytes(data)
                pairs[name] = (sha256(data).hexdigest(), sha256(b"projected").hexdigest())
            with patch.object(reader, "original_set", return_value=pairs):
                status, report = invoke(tmp)
                self.assertEqual((status, report["counts"]), (0, {"matching": 3}))
                (root / "evidence/item-0").write_bytes(b"projected")
                (root / "evidence/item-1").write_bytes(b"different")
                status, report = invoke(tmp)
                self.assertEqual(status, 3)
                self.assertEqual(report["counts"], {"matching": 1, "public_copy": 1, "different": 1})

    def test_no_partial_receipt_on_input_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, report = invoke(Path(tmp) / "absent")
        self.assertEqual(code, 2)
        self.assertFalse(report["comparison_complete"])
        self.assertNotIn("counts", report)


if __name__ == "__main__":
    unittest.main()
