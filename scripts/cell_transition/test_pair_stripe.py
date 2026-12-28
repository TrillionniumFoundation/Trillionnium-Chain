"""Ordinary synthetic stripe, range and capacity examples."""
import unittest

from pair_stripe import collect, encode, restore


class StripeTest(unittest.TestCase):
    def test_known_example(self):
        self.assertEqual(encode(bytes([1,2,3,7,11])),
                         (bytes([1,3,11]), bytes([2,7]), bytes([3,4,11])))

    def test_every_small_span(self):
        for size in range(18):
            data = bytes(range(size))
            shards = encode(data)
            for missing in range(3):
                for i in range(size+1):
                    for j in range(i, size+1):
                        fetched = []
                        def read(d, a, n):
                            self.assertNotEqual(d, missing)
                            fetched.append(n)
                            return shards[d][a:a+n]
                        self.assertEqual(restore(size, [(i,j)], missing, read), [data[i:j]])
                        self.assertLessEqual(sum(fetched), j-i+1)
                        if i == 0 and j == size:
                            self.assertEqual(sum(fetched), size)

    def test_joint_read_and_recovery(self):
        data = bytes(range(231))
        shards = encode(data)
        for missing in range(3):
            spans = [(31,100), (97,201), (31,100), (0,31), (201,len(data))]
            bills = []
            def read(d, a, n):
                self.assertNotEqual(d, missing)
                bills.append(n)
                return shards[d][a:a+n]
            self.assertEqual(restore(len(data), spans, missing, read), [data[a:b] for a,b in spans])
            self.assertEqual(sum(bills), len(data))

    def test_capacity(self):
        for size in range(1,22):
            actual = list(map(len, encode(bytes(size))))
            options = [(i+j+k, max(i,j,k))
                       for i in range(size+1) for j in range(size+1) for k in range(size+1)
                       if min(i+j,j+k,i+k) >= size]
            self.assertEqual((sum(actual), max(actual)), min(options))

    def test_coalescing(self):
        calls = []
        def read(d,a,n):
            calls.append((d,a,n))
            return bytes(range(a,a+n))
        self.assertEqual(collect([(2,2,5),(2,1,3),(2,5,6)],read),
                         [bytes([2,3,4]),bytes([1,2]),bytes([5])])
        self.assertEqual(calls, [(2,1,5)])


if __name__ == "__main__":
    unittest.main()
