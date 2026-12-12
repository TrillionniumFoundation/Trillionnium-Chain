"""Private focused compiler/readback and fail-closed package controls."""
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.auth_delta_candidate import build as pack


class AuthDeltaPackage(unittest.TestCase):
    def test_exact_both_stock_pair_and_refusals(self):
        with tempfile.TemporaryDirectory(prefix="trnm-auth-package-positive-") as temp:
            parent=Path(temp)
            path=parent/"pair"
            expected=pack.build(path)
            self.assertEqual(pack.verify(path),expected)
            self.assertEqual(set(expected["images"]),{"adf-direct.so","adf-selfhost.so",
                                                     "dtr2-direct.so","dtr2-selfhost.so"})

            def original(pathname,replacement,reason):
                leaf=path/pathname
                saved=leaf.read_bytes()
                try:
                    if replacement is None:
                        leaf.unlink()
                    else:
                        leaf.write_bytes(replacement)
                    with self.assertRaisesRegex(ValueError,reason):
                        pack.verify(path)
                finally:
                    leaf.write_bytes(saved)

            artifact=path/"adf-direct.so"
            original(artifact.name,None,"missing package piece")
            raw=artifact.read_bytes()
            original(artifact.name,raw[:-1]+bytes([raw[-1]^1]),"digest or size")
            receipt=path/pack.RECEIPT
            for field in ("sha256","exports"):
                manifest=json.loads(receipt.read_bytes())
                del manifest["images"][artifact.name][field]
                original(receipt.name,json.dumps(manifest).encode(),"receipt")
            def wrong_source(pathname,limit):
                data=read(pathname,limit)
                return data+b"\n" if pathname.name=="sqlite_auth_delta_frontier.hepta" else data
            read=pack.read
            with patch.object(pack,"read",wrong_source):
                with self.assertRaisesRegex(ValueError,"piece source"):
                    pack.verify(path)
            with tempfile.NamedTemporaryFile(prefix="trnm-auth-package-dirty-control-",dir=pack.ROOT):
                with self.assertRaisesRegex(ValueError,"clean exact tree"):
                    pack.verify(path)
            self.assertEqual(pack.verify(path),expected)
            print(json.dumps({"pair":expected["images"],"head":expected["head"],"tree":expected["tree"],
                              "negative_controls":6,"node_integration":False},sort_keys=True))

if __name__=="__main__":
    unittest.main()
