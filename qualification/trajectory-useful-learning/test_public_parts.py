import gzip
import unittest
import zlib

from public_parts import Stream,batches,identity


class StreamTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"repeated row\n"*400000
        self.encoded = gzip.compress(self.raw,mtime=0)
        self.row = dict(original_identity=identity(self.raw),encoded_identity=identity(self.encoded),
                        encoding="gzip")

    def test_subdivided_input(self):
        for step in (1,17,len(self.encoded)):
            state = Stream(self.row)
            for i in range(0,len(self.encoded),step):
                state.consume(self.encoded[i:i+step])
            state.finish()

    def test_size_limits(self):
        a = [(str(i),{"bytes":m}) for i,m in enumerate([8,5,0,2,4])]
        self.assertEqual(list(batches(a,8)),[a[:1],a[1:4],a[4:]])
        with self.assertRaises(ValueError):
            list(batches(a,7))

    def test_missing_or_changed_bytes(self):
        for data in (self.encoded[:-1],self.encoded+b"x",b"invalid"):
            state = Stream(self.row)
            with self.assertRaises((ValueError,zlib.error)):
                state.consume(data)
                state.finish()
        state = Stream(dict(self.row,original_identity=identity(self.raw[:-1])))
        with self.assertRaises(ValueError):
            state.consume(self.encoded)

    def test_empty_and_raw_records(self):
        for raw in (b"",b"part"):
            state = Stream(dict(original_identity=identity(raw),encoded_identity=identity(raw),
                                encoding="identity"))
            state.consume(raw)
            state.finish()
