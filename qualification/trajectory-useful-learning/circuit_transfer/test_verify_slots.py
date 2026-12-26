from itertools import combinations, product
import unittest

from verify_slots import certificate, check_tree, eligible, git_id


class SlotTests(unittest.TestCase):
    def test_all_three_by_three(self):
        possible = list(product("abc", range(3)))
        for mask in range(1 << len(possible)):
            edges = {e for i, e in enumerate(possible) if mask & (1 << i)}
            best = max(n for n in range(4) if any(
                all(len(set(x)) == n for x in zip(*candidate))
                for candidate in combinations(edges, n)))
            proof = certificate(edges)
            self.assertEqual(proof["matching"], best)
            self.assertEqual(proof["cover_paths"]+proof["cover_blobs"], best)

    def test_mixed_modes(self):
        blob = git_id(b"blob", b"x")
        raw = b"100644 a\0"+bytes.fromhex(blob)
        directory = git_id(b"tree", raw)
        outer = git_id(b"tree", b"100755 d.c\0"+bytes.fromhex(blob)+b"40000 d\0"+
                       bytes.fromhex(directory))
        rows = [("d", "040000", directory), ("d/a", "100644", blob),
                ("d.c", "100755", blob)]
        check_tree(rows, outer)
        with self.assertRaisesRegex(ValueError, "tree identity"):
            check_tree([rows[0], rows[1], ("d.c", "100644", blob)], outer)

    def test_assignment(self):
        self.assertTrue(eligible("src/module/ok.rs"))
        self.assertTrue(eligible("src/a_tests.rs"))
        for path in ("tests/ok.rs", "src/tests.rs", "src/tests/example.rs", "src/x.md"):
            self.assertFalse(eligible(path))


if __name__ == "__main__":
    unittest.main()
