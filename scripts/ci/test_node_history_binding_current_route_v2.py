from pathlib import Path
import unittest
from unittest.mock import patch
from hia.tools.node_history_binding_current_route_v2 import (
    OLD, CURRENT, OLD_LOCK, CURRENT_LOCK, HISTORY_OLD, HISTORY_CURRENT,
    BINDING_OLD, BINDING_CURRENT, ADMISSION, historical_partition_identity, route,
)
from hia.tools.component_partition import flatten

ROOT = Path(__file__).resolve().parents[2]
class IdentityCase(unittest.TestCase):
    def __init__(self, name):
        super().__init__("runTest")
        self.name = name
    def id(self):
        return self.name

class CurrentReferenceDiscoveryTests(unittest.TestCase):
    def test_current_exact_discovery_and_partition_assignment(self):
        unrelated = "hia.tests.other.Other.test_unchanged"
        ids = sorted(OLD | CURRENT) + [unrelated]
        def suite():
            return unittest.TestSuite(IdentityCase(x) for x in ids)
        self.assertEqual({x.id() for x in flatten(route(suite(),ROOT))}, CURRENT | {unrelated})
        self.assertEqual(historical_partition_identity(HISTORY_CURRENT), HISTORY_OLD)
        self.assertEqual(historical_partition_identity(BINDING_CURRENT), BINDING_OLD)
        for name in ADMISSION:
            self.assertEqual(historical_partition_identity(name), HISTORY_OLD)
        self.assertIsNone(historical_partition_identity(unrelated))
        with patch("hia.tools.node_history_binding_current_route_v2.hashlib.sha256") as digest:
            digest.return_value.hexdigest.return_value = OLD_LOCK
            self.assertEqual({x.id() for x in flatten(route(suite(),ROOT))}, OLD | {unrelated})
            digest.return_value.hexdigest.return_value = "unknown"
            with self.assertRaises(ValueError):
                route(suite(),ROOT)
        for bad in (ids[:-2], ids+[HISTORY_CURRENT], ids+[HISTORY_CURRENT+"extra"]):
            with self.assertRaises(ValueError):
                route(unittest.TestSuite(IdentityCase(x) for x in bad),ROOT)
