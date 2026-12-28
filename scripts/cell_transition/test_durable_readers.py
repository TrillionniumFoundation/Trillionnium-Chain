"""Positive examples for the TRS1 single-coordinator profile."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from durable_readers import Coordinator, acquire, inventory


def publish(path, number, budget):
    values = [b"four"] * 9 + [b"v" + bytes([48 + number])]
    data = {hashlib.sha256(b).hexdigest(): b for b in values}
    wire = b"HCT1\x00\x0a" + b"".join(
        bytes([i]) + len(b).to_bytes(2, "big") + hashlib.sha256(b).digest()
        for i, b in enumerate(values))
    pin = hashlib.sha256(wire).hexdigest()
    db = Coordinator(path, capacity=budget, chunk=2, slots=2)
    try:
        if not db.prepare(pin, wire):
            return None
        while db.prefetch(lambda k, a, n: data[k][a:a+n]):
            db.commit_one()
        return db.publish(pin), db.tally["received"]
    finally:
        db.close()


class TestLeases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "release.trs1"
        self.assertEqual(publish(self.path, 1, 8), (1, 6))

    def test_retention_backpressure_and_release(self):
        with acquire(self.path) as old:
            self.assertEqual(publish(self.path, 2, 8), (2, 2))
            self.assertIsNone(publish(self.path, 3, 8))
            self.assertEqual(inventory(self.path)["retained"], 2)
            self.assertEqual(old.read(9, 0, 2), b"v1")
        self.assertEqual(inventory(self.path)["reclaimable"], 2)
        self.assertEqual(publish(self.path, 3, 8), (3, 2))
        self.assertEqual(inventory(self.path)["reserved"], 6)

    def test_live_subprocess_across_reopens(self):
        script = """
import sys
sys.path.insert(0, sys.argv[1])
from durable_readers import acquire
with acquire(sys.argv[2]) as reader:
    print(reader.epoch, flush=True)
    if input() == "read":
        print(reader.read(9, 0, 2).decode(), flush=True)
"""
        args = [sys.executable, "-ISB", "-c", script, str(HERE), str(self.path)]
        with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as child:
            self.assertEqual(child.stdout.readline().strip(), "1")
            self.assertEqual(publish(self.path, 2, 8), (2, 2))
            with acquire(self.path) as mid:
                self.assertEqual(publish(self.path, 1, 8), (3, 0))
                self.assertEqual(mid.read(9, 0, 2), b"v2")
                with acquire(self.path) as new:
                    self.assertEqual(new.epoch, 3)
                    self.assertEqual(inventory(self.path)["held"], [1, 2, 3])
            self.assertEqual(child.communicate("read\n", timeout=20)[0].strip(), "v1")
            self.assertEqual(child.returncode, 0)
        self.assertEqual(inventory(self.path)["held"], [])


if __name__ == "__main__":
    unittest.main(testRunner=unittest.TextTestRunner(stream=sys.stdout, verbosity=2))
