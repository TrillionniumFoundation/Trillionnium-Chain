import json
import unittest

from run import HERE, verify


class RecordedPhases(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in (HERE / "phases.jsonl").read_text().splitlines()]

    def test_record(self):
        verify(self.rows)
        self.assertEqual(sum(row["readbacks"] for row in self.rows), 4)

    def test_wrong_sequence(self):
        for i in range(7):
            with self.subTest(i=i), self.assertRaises(ValueError):
                verify(self.rows[:i] + self.rows[i+1:])
        with self.assertRaises(ValueError):
            verify(self.rows[::-1])

    def test_pending_and_expiry(self):
        for i, key, value in [(1, "active", 1), (4, "expired", 0), (5, "active", False)]:
            with self.subTest(i=i), self.assertRaises(ValueError):
                verify(self.rows[:i] + [{**self.rows[i], key: value}] + self.rows[i+1:])

    def test_shared_environment(self):
        for i, key, value in [(3, "copied", 8416), (4, "occupied", 4096), (6, "copied", 0)]:
            with self.subTest(i=i), self.assertRaises(ValueError):
                verify(self.rows[:i] + [{**self.rows[i], key: value}] + self.rows[i+1:])


if __name__ == "__main__":
    unittest.main()
