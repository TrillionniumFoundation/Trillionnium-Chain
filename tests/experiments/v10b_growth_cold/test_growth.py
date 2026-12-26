"""Arithmetic checks on the readback, requiring no native build."""
import json
import unittest
from verify import D, verify


class Growth(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads((D / "execution.json").read_bytes())

    def test_result(self):
        self.assertEqual(verify(self.doc)["active"], 4 + 255 * 256 + 252 + 1)

    def test_accounting(self):
        s = self.doc["transcript"]
        for old, new in (('"height":16,', '"height":15,'),
                         ('"recovered_generation":257', '"recovered_generation":256'),
                         ('"sender_nonces":[16384', '"sender_nonces":[16383'),
                         ('"issued":40257000', '"issued":40257001'),
                         ('"working_count":25', '"working_count":26'),
                         ('"encoded_commitment":"4753', '"encoded_commitment":"4754'),
                         ('"production_activation":false', '"production_activation":true')):
            with self.subTest(key=old):
                self.assertIn(old, s)
                with self.assertRaises(ValueError):
                    verify({**self.doc, "transcript": s.replace(old, new, 1)})


if __name__ == "__main__":
    unittest.main()
