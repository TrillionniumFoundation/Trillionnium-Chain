from collections import Counter
from pathlib import Path
import tempfile
import unittest

from public_bridge_trace_run import FIXTURES, ORDERS, PARTIAL, CANCEL, schedule
from public_bridge_trace_report import read_trial, panel, changes


def trial(name, rows, passed):
    prefix = "cell::bep52_storage::peer::tests::window::parallel_controls::"
    status = "ok. 1 passed; 0 failed" if passed else "FAILED. 0 passed; 1 failed"
    return (f"test {prefix}{name} ... " + "\n".join(
        f"CELL_OBS {index} {role} {event} 0 0" for index,(role,event) in enumerate(rows))
        + f"\ntest result: {status}; 0 ignored; 0 measured; 1023 filtered out;\n")


class TraceTests(unittest.TestCase):
    def test_balance(self):
        runs = list(schedule())
        self.assertEqual(len(runs), 144)
        inputs = Counter((arm, order, name) for arm, _, order, name in runs[::2])
        for name in FIXTURES:
            for order in ORDERS:
                self.assertEqual([inputs[arm, order, name] for arm in (0, 1)], [6, 6])
        for left, right in zip(runs[::2], runs[1::2]):
            self.assertEqual(left[1:], right[1:])
            self.assertNotEqual(left[0], right[0])

    def test_partial_requires_actual_fault_before_refusal(self):
        rows = [(0,"connect"), (2,"connect"), (0,"server_partial_sent"), (2,"stored"),
                (0,"active_failure"), (2,"stored"), (0,"client_return")]
        self.assertEqual(read_trial(trial(PARTIAL, rows, True), PARTIAL)[:2], (True, True))
        rows[4], rows[2] = rows[2], rows[4]
        self.assertEqual(read_trial(trial(PARTIAL, rows, True), PARTIAL)[:2], (True, False))

    def test_two_distinct_cancellations(self):
        rows = [(0,"connect"), (1,"connect"), (0,"server_cancels"), (0,"client_return")]
        self.assertEqual(read_trial(trial(CANCEL, rows, True), CANCEL)[:2], (True, False))
        rows.append((0,"server_cancels"))
        self.assertEqual(read_trial(trial(CANCEL, rows, True), CANCEL)[:2], (True, False))
        rows[-1] = (1,"server_cancels")
        self.assertEqual(read_trial(trial(CANCEL, rows, False), CANCEL)[:2], (False, True))

    def test_incomplete_or_mislabeled(self):
        rows = [(0,"connect"), (2,"connect"), (0,"client_return")]
        log = trial(PARTIAL, rows, False)
        for item in (log.replace("1023 filtered", "1022 filtered"),
                     log.replace("CELL_OBS 2", "CELL_OBS 0"),
                     log.replace("client_return", "no_return"), log + log, log + "CELL_OBS "):
            with self.assertRaises(ValueError):
                read_trial(item, PARTIAL)
        with self.assertRaises(ValueError):
            read_trial(log, CANCEL)

    def test_require_entire_matrix(self):
        with tempfile.TemporaryDirectory() as path:
            with self.assertRaises(ValueError):
                panel(Path(path), ".")

    def test_reject_unrelated_source(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            for name in ("base", "sync"):
                folder = root / name / "trillionnium"
                folder.mkdir(parents=True)
                (folder / "Cargo.lock").write_text(name)
            with self.assertRaises(ValueError):
                changes(root / "base", root / "sync", False)


if __name__=="__main__":
    unittest.main()
