"""Keep the current ARM inverse exact while retaining the full x64 reader chain."""
import unittest

from hia.platform.worker_decisions_aarch64_v2 import source_history as history


class ArmCurrentHistory(unittest.TestCase):
    def test_complete_current_inverse_and_forward(self):
        contract = history.contract()
        for name, row in contract["sources"].items():
            current = history.read(history.ROOT / name)[0]
            recovered = history.inverse(name, current)
            self.assertEqual(history.identity(recovered), row["previous"])

    def test_current_main_and_library_mutations_are_refused(self):
        for name in history.contract()["sources"]:
            current = history.read(history.ROOT / name)[0]
            for mutation in (current + b"\n", current[:-1], b"// changed\n" + current):
                with self.assertRaisesRegex(ValueError, "exact current ARM caller"):
                    history.inverse(name, mutation)

    def test_original_thirty_roster_excludes_leaf_and_path_owners(self):
        rows = history.contract()["original_entries"]
        self.assertEqual(len(rows), 30)
        self.assertEqual(len({row[2] for row in rows}), 30)
        self.assertNotIn("trnm_worker_shell_leaf_hia_v1", {row[2] for row in rows})
        self.assertNotIn("trnm_worker_shell_program_hia_v1", {row[2] for row in rows})


if __name__ == "__main__":
    unittest.main()
