"""Exact frozen source archive verification controls; no native pass here."""
import pathlib,tempfile,unittest
from unittest.mock import patch
from hia.tests import node_resource_snapshot_fold_historical_current_v2 as historical

class NodeResourceSnapshotHistoricalSourceV2(unittest.TestCase):
    def test_exact_public_source_and_historical_projection_identity(self):
        actual=historical.archive_members()
        self.assertEqual(set(actual),set(historical.HISTORICAL_MEMBERS))
        with historical.historical_context():
            self.assertEqual(historical.current.sha(historical.original.frozen_oracle_lock()),
                             historical.current.HISTORICAL_PROJECTION_SHA)
        # All actual executable source inputs of the versioned route are fenced.
        # These lock/archive files are not covered by the usual *.py/*.json glob.
        from hia.tools import qualify
        paths=(historical.ARCHIVE,historical.current.HISTORICAL_PROJECTION,
               historical.current.OLD_WORKSPACE_FIXTURE,*historical.current.LOCK_PATHS)
        observed=qualify.sources()
        for name in paths:
            self.assertEqual(observed[name],historical.current.sha((historical.ROOT/name).read_bytes()),name)

    def test_archive_bytes_tamper_trailing_or_missing_refuse(self):
        raw=(historical.ROOT/historical.ARCHIVE).read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp);p=root/historical.ARCHIVE;p.parent.mkdir(parents=True)
            for changed in (raw[:-1],raw+b"x",bytes([raw[0]^1])+raw[1:]):
                p.write_bytes(changed)
                with self.assertRaisesRegex(ValueError,"archive identity"):historical.archive_members(root)
            p.unlink()
            with self.assertRaises((ValueError,FileNotFoundError)):historical.archive_members(root)
