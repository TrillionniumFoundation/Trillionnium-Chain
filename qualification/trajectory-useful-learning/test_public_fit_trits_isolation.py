"""Keep the distinct seven-process retraining and three-state directory records separate."""
from hashlib import sha256
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
# Original compact study at c4f16796089000ecf0ae54f8358b45a00da86c73
ORIGINAL = {
    "public_fit_compact.md": "9be8f6765c6fb71ea87fe51410e9c95f1f1fb1a74d7b0b4bc9b84885bd5dcdbb",
    "public_fit_compact.py": "be41ffaeaefc77e1675cacee63c5025f1bdefc327ba5b60dc1f5778dc7b7c5b1",
    "public_fit_compact_repeat.json": "7697a1eb4211330cd3a57fb524667d93f3c46c38e671a4edeecf7d55b5f4d454",
    "public_fit_compact_results.json": "f7b5c4a1370ecd514b1368c6c3a71a00e1ff32810d554f2fd4bc4107ea75b93b",
    "public_fit_compact_run.py": "1526e403d19e2d753816d5a8effb5d2a63139679d2511319f389f4fc9971367c",
    "public_fit_compact_times.json": "7c00d8927e0cfb839e0b71c4ed157d21524c2f2845857f5b7bf3f3d139be3463",
}


class Studies(unittest.TestCase):
    def test_original_study_and_separate_namespace(self):
        for name,digest in ORIGINAL.items():
            with self.subTest(name=name):
                self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(),digest)
                trits = HERE/name.replace("public_fit_compact","public_fit_trits")
                self.assertNotEqual(sha256(trits.read_bytes()).hexdigest(),digest)
        self.assertIn("import public_fit_trits as compact",(HERE/"public_fit_trits_run.py").read_text())
