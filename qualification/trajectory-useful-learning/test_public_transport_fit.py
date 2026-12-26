import json
import unittest

import public_transport_fit as fit
import public_transport_native as native
from public_transport_source import HERE, digest


class TransportFit(unittest.TestCase):
    def test_calibration_ties(self):
        raw = [bytes(native.SIZE), bytes([1])*native.SIZE]
        costs = [(4,4,4),(5,5,5)]
        rule = fit.bucket_rule(raw,costs)
        self.assertEqual(rule,[0]*16)
        _,refs = fit.calibration(raw,costs,rule)
        self.assertEqual(refs,{"accuracy":"zlib9","bytes":"zlib9"})
        self.assertEqual([fit.bucket(x) for x in raw],[0,15])

    def test_vector(self):
        raw = native.compact(native.observations([(bytes([1])*64,0)]*64))
        row = fit.vector(raw)
        self.assertEqual(len(row),64)
        self.assertEqual(row[:16],bytes([1])*16)
        self.assertEqual(row[:16],row[32:48])
        self.assertEqual(set(row),{0,1})
        with self.assertRaises(ValueError):
            fit.encode(raw,3)
        with self.assertRaises(ValueError):
            fit.encode(raw[:-1],1)

    def test_rule(self):
        raw = [bytes(native.SIZE), bytes([1])*native.SIZE]
        costs = [(2,3,1),(1,3,6)]
        rule = fit.bucket_rule(raw,costs)
        self.assertEqual(rule, [2]+[0]*15)
        self.assertEqual(fit.predict(raw,"buckets",None,rule,None)[0],[2,0])

    def test_record(self):
        raw = (HERE/"public_transport_lock.json").read_bytes()
        self.assertEqual(digest(raw),"550af02de54bc093367a7c9e412612aad54689a12c6abeb2c40e6c7fb885abe4")
        lock = json.loads(raw)
        self.assertEqual(lock["sources"],fit.pins())
        self.assertEqual(lock["binary"],native.BINS)
        self.assertEqual(lock["external_panels_scored"],0)
        self.assertEqual(lock["hia"]["results"]["codec"]["coordinates"],195)
        self.assertEqual(lock["hia"]["results"]["altered-codec"]["status"],103)
        self.assertEqual(lock["parameters"],195)
        self.assertFalse(lock["hia"]["build"]["fallback_used"])
        self.assertFalse(lock["hia"]["build"]["python_emitter_used"])
        for name in lock["inventory"]:
            self.assertIn(name,("train","calibration"))
        scores = lock["calibration"]
        self.assertEqual(lock["references"]["accuracy"],max(fit.MODES,key=lambda k:scores[k]["correct"]))
        self.assertEqual(lock["references"]["bytes"],min(fit.MODES,key=lambda k:scores[k]["bytes"]))
