"""Exercise only the repository's in-memory arithmetic fixture. No live campaigns."""
import contextlib
import io
import json
import unittest
from unittest.mock import patch

import pn5_streams as S
import test_pn5_paired as T


class StreamAccounting(unittest.TestCase):
    def setUp(self):
        with patch.object(T.F, "fixture", T.rotated):
            self.f = T.F.Synthetic()
        self.plan = T.panel(self.f)
        self.parts = {}
        for row in self.f.rows.values():
            self.parts.setdefault(row["operator"], []).append(json.dumps(row).encode())

    def run_review(self, parts=None):
        f = self.f
        if parts is None:
            parts = self.parts.items()
        return S.review(f.m, [(op, b"\n".join(lines)) for op, lines in parts],
                        f.side, f.reg, f.journal, f.root, f.store.get,
                        self.plan, S.P.R.H(self.plan))

    def test_same_arithmetic_and_reconciliation(self):
        out = self.run_review(reversed(list(self.parts.items())))
        self.assertEqual(out["paired"], T.report(self.f, self.plan))
        self.assertEqual(out["paired"]["satisfied"], 6)
        self.assertTrue(out["local_checks_met"])
        counts = out["operator_streams"]
        self.assertEqual(sum(rec["receipt_present"]["scheduled"] for rec in counts.values()), 49)
        self.assertEqual(sum(rec["receipt_present"]["timely"] for rec in counts.values()), 48)
        self.assertEqual(counts["o0"]["receipt_present"]["terminal_not_timely"], 1)
        self.assertEqual(out["paired"]["base"]["repair"]["reconciled"], [T.F.SRC])
        for k, v in T.R.C.DISABLED.items():
            self.assertEqual(out[k], v)

    def test_absent_stream_is_not_dropped_from_the_schedule(self):
        expected = len(self.parts.pop("o2"))
        out = self.run_review()
        self.assertFalse(out["local_checks_met"])
        self.assertEqual(out["absent_streams"], ["o2"])
        self.assertEqual(out["paired"]["base"]["receipt_present_totals"]["scheduled"], 49)
        self.assertEqual(out["operator_streams"]["o2"]["declared"]["missing"], expected)
        self.assertIsNone(out["operator_streams"]["o2"]["input"])
        self.parts["o2"] = []
        empty = self.run_review()
        self.assertEqual(empty["absent_streams"], [])
        self.assertFalse(empty["local_checks_met"])
        self.assertEqual(empty["operator_streams"]["o2"]["input"]["size_bytes"], 0)
        self.assertEqual(empty["operator_streams"]["o2"]["declared"]["missing"], expected)

    def test_absent_terminal_receipt_remains_a_declared_row(self):
        del self.f.store[self.f.rows[T.F.SRC]["raw_receipt_sha256"]]
        out = self.run_review()
        self.assertFalse(out["local_checks_met"])
        row = out["operator_streams"]["o0"]
        self.assertEqual(row["declared"]["missing"], 0)
        self.assertEqual(row["receipt_present"]["missing"], 1)
        self.assertEqual(out["paired"]["base"]["repair"]["open_pairs"], [T.F.SRC])

    def test_stream_identity_and_original_duplicate_check(self):
        inputs = list(self.parts.items())
        with self.assertRaisesRegex(ValueError, "UNKNOWN_OR_DUPLICATE_STREAM"):
            self.run_review(inputs + [inputs[0]])
        with self.assertRaisesRegex(ValueError, "STREAM_OPERATOR"):
            self.run_review([("o0", self.parts["o1"])])
        self.parts["o0"].append(self.parts["o0"][0])
        with self.assertRaisesRegex(ValueError, "DUPLICATE_OBSERVATION"):
            self.run_review()

    def test_original_combined_size_bound(self):
        sizes = [len(b"\n".join(group)) for group in self.parts.values()]
        with patch.object(S.W, "MAX_FILE", sum(sizes)-1):
            with self.assertRaisesRegex(ValueError, "OBSERVATIONS_SIZE"):
                self.run_review()

    def test_cli_in_memory_only(self):
        f = self.f
        docs = dict(manifest=f.m, sidecar=f.side, registration=f.reg,
                    journal=f.journal, pairs=self.plan)
        raw = {k: json.dumps(v).encode() for k, v in docs.items()}
        raw.update({op: b"\n".join(group) for op, group in self.parts.items()})
        argv = ["pn5_streams.py", *docs, "--objects", "mem", "--registration-sha256", f.root,
                "--pairs-sha256", S.P.R.H(self.plan)]
        for op in self.parts:
            argv += ["--stream", op, op]

        def read(path):
            return raw[path] if isinstance(path, str) else f.store[path.name]

        for cmd, expected in ((argv, 0), (argv[:-3], 2)):
            out = io.StringIO()
            with patch("sys.argv", cmd), patch.object(S.W, "bounded", read), contextlib.redirect_stdout(out):
                self.assertEqual(S.main(), expected)
            content = json.loads(out.getvalue())
            self.assertEqual(content["status"], "HOLD_NO_GO")
            self.assertEqual(content["paired"]["base"]["declared_totals"]["scheduled"], 49)
            self.assertEqual(len(content["raw_input_sha256"]), 5)


if __name__ == "__main__":
    unittest.main()
