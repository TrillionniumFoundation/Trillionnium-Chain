import json
import unittest

from check import HERE, check
from prepare import CHECKS, HELPER, NAME, NEW, edit


class TestSignal(unittest.TestCase):
    def test_receipts(self):
        check(json.loads((HERE / "receipts.json").read_bytes()))

    def test_first_only(self):
        self.assertIn("pending.take()", HELPER)
        self.assertEqual(HELPER.count("send(())"), 1)
        self.assertIn("sync_channel(1)", NEW)
        self.assertIn("from_secs(5)", NEW)
        self.assertLess(NEW.index("let task_guard"), NEW.index("thread::spawn"))
        self.assertLess(NEW.index(".recv_timeout"), NEW.index("cell.row.try_lock()"))

    def test_original_assertions_remain(self):
        old = ("#[cfg(test)]\n    fn " + NAME + "() {\n"
               "        // Stop the live reader\n        let reader_entered = loop {\n        };\n"
               "        let second = observer.connection();\n        drop(task_guard);\n"
               "        assert!(reader_entered);\n        assert!(second_retained, \"retained\");\n"
               "        assert!(closed.coverage_complete());\n    }\n")
        result = edit(old.encode()).decode()
        self.assertIn(NEW, result)
        self.assertIn(CHECKS, result)
        self.assertIn(old[old.index("        assert!(second_retained,"):], result)
        self.assertLess(result.index("let second"), result.index("drop(task_guard)"))
        self.assertNotIn("let reader_entered = loop", result)


if __name__ == "__main__":
    unittest.main()
