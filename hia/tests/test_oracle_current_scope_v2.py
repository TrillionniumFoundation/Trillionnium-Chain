"""Current exact old/new lock and complete Oracle route controls."""
from pathlib import Path
import hashlib
import tempfile
import unittest
from unittest.mock import patch
from hia.tools import oracle_current_scope_v2 as scope
from hia.tools.component_partition import flatten,group_for,PLANS
from hia.tests import test_oracle,test_oracle_current_v2,test_m05_local_pool_policy
from hia.tests import test_node_resource_snapshot_fold,test_node_resource_snapshot_fold_live_pair_current_v2,test_node_resource_snapshot_historical_source_v2
from hia.tests import test_worker_journal_value_validate,test_worker_journal_value_validate_current_v2
from hia.tests import (test_node_history_native_delta_row,test_node_history_native_delta_row_current_v2,
                       test_m15_protected_owner_binding,test_m15_protected_owner_binding_current_v2,
                       test_node_history_binding_current_scope_v2)

class OracleCurrentRoute(unittest.TestCase):
    def both(self):
        loader=unittest.defaultTestLoader
        other=unittest.TestCase()
        return unittest.TestSuite([loader.loadTestsFromTestCase(test_oracle.OracleNativeTests),
                                   loader.loadTestsFromTestCase(test_oracle_current_v2.OracleNativeTests),
                                   loader.loadTestsFromTestCase(test_m05_local_pool_policy.M05LocalPoolPolicy),
                                   loader.loadTestsFromTestCase(test_node_resource_snapshot_fold.NodeResourceSnapshotFold),
                                   loader.loadTestsFromTestCase(test_node_resource_snapshot_fold_live_pair_current_v2.NodeResourceSnapshotLivePairCurrentV2),
                                   loader.loadTestsFromTestCase(test_node_resource_snapshot_historical_source_v2.NodeResourceSnapshotHistoricalSourceV2),
                                   loader.loadTestsFromTestCase(test_worker_journal_value_validate.WorkerJournalValueValidate),
                                   loader.loadTestsFromTestCase(test_worker_journal_value_validate_current_v2.WorkerJournalValueValidateCurrentV2),
                                   loader.loadTestsFromTestCase(test_node_history_native_delta_row.NodeHistoryNativeDeltaRow),
                                   loader.loadTestsFromTestCase(test_node_history_native_delta_row_current_v2.NodeHistoryNativeDeltaRowCurrentV2),
                                   loader.loadTestsFromTestCase(test_m15_protected_owner_binding.M15ProtectedOwnerBinding),
                                   loader.loadTestsFromTestCase(test_m15_protected_owner_binding_current_v2.M15ProtectedOwnerBindingCurrentV2),
                                   loader.loadTestsFromTestCase(test_node_history_binding_current_scope_v2.CurrentOrdinaryReferenceScopeTests),other])

    def test_exact_method_swap_preserves_full_original_and_current_rosters(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);lock=root/"trillionnium/Cargo.lock";lock.parent.mkdir();lock.write_bytes(b"fixture")
            # Branch-only unit probe never asserts actual lock bytes; committed digest
            # proof and actual current Cargo builds are distinct acceptance controls.
            for digest,prefix,other in ((scope.OLD_LOCK,scope.OLD,scope.CURRENT),(scope.CURRENT_LOCK,scope.CURRENT,scope.OLD)):
                with patch.object(scope.hashlib,"sha256") as sha:
                    sha.return_value.hexdigest.return_value=digest
                    actual=list(flatten(scope.route(self.both(),root)))
                ids=[c.id() for c in actual]
                self.assertEqual(len(ids),33 if digest==scope.OLD_LOCK else 39)
                self.assertEqual(tuple(x.removeprefix(prefix) for x in ids if x.startswith(prefix)),scope.METHODS)
                self.assertFalse(any(x.startswith(other) for x in ids))
                for x in ids[:19]: self.assertEqual(group_for(x),"oracle")
                self.assertIn(scope.M05_OLD if digest==scope.OLD_LOCK else scope.M05_CURRENT,ids)
                self.assertNotIn(scope.M05_CURRENT if digest==scope.OLD_LOCK else scope.M05_OLD,ids)
                for plan in PLANS:
                    self.assertEqual(group_for(scope.M05_CURRENT,plan),group_for(scope.M05_OLD,plan))
                    for method in scope.SNAPSHOT_METHODS:
                        self.assertEqual(group_for(scope.SNAPSHOT_CURRENT+method,plan),group_for(scope.SNAPSHOT_OLD+method,plan))
                    for method in scope.SNAPSHOT_ADMISSION_METHODS:
                        self.assertEqual(group_for(scope.SNAPSHOT_ADMISSION+method,plan),group_for(scope.SNAPSHOT_OLD+scope.SNAPSHOT_METHODS[0],plan))
                snapshot=scope.SNAPSHOT_OLD if digest==scope.OLD_LOCK else scope.SNAPSHOT_CURRENT
                self.assertEqual({x for x in ids if x.startswith(snapshot)},{snapshot+x for x in scope.SNAPSHOT_METHODS})
                worker=scope.WORKER_VALUE_OLD if digest==scope.OLD_LOCK else scope.WORKER_VALUE_CURRENT
                worker_methods=scope.WORKER_VALUE_METHODS if digest==scope.OLD_LOCK else scope.WORKER_VALUE_CURRENT_METHODS
                self.assertEqual({x for x in ids if x.startswith(worker)},{worker+x for x in worker_methods})
                other_worker=scope.WORKER_VALUE_CURRENT if digest==scope.OLD_LOCK else scope.WORKER_VALUE_OLD
                self.assertFalse(any(x.startswith(other_worker) for x in ids))
                for plan in PLANS:
                    for method in scope.WORKER_VALUE_METHODS:
                        self.assertEqual(group_for(scope.WORKER_VALUE_CURRENT+method,plan),
                                         group_for(scope.WORKER_VALUE_OLD+method,plan))
                unwanted=scope.SNAPSHOT_CURRENT if digest==scope.OLD_LOCK else scope.SNAPSHOT_OLD
                self.assertFalse(any(x.startswith(unwanted) for x in ids))
                self.assertEqual({x for x in ids if x.startswith(scope.SNAPSHOT_ADMISSION)},
                                 set() if digest==scope.OLD_LOCK else {scope.SNAPSHOT_ADMISSION+x for x in scope.SNAPSHOT_ADMISSION_METHODS})
    def test_unknown_lock_missing_duplicate_or_incomplete_roster_refuse(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);lock=root/"trillionnium/Cargo.lock";lock.parent.mkdir()
            with self.assertRaises(ValueError):scope.route(self.both(),root)
            lock.write_bytes(b"not actual lock")
            with self.assertRaisesRegex(ValueError,"Unreviewed"):scope.route(self.both(),root)
            with patch.object(scope.hashlib,"sha256") as sha:
                sha.return_value.hexdigest.return_value=scope.CURRENT_LOCK
                for bad in (unittest.defaultTestLoader.loadTestsFromTestCase(test_oracle.OracleNativeTests),unittest.TestSuite([self.both(),self.both()])):
                    with self.assertRaises(ValueError):scope.route(bad,root)
