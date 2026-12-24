"""Current workspace/fuzz lock provenance only; original .149 projection is independent."""
from __future__ import annotations
import os
from pathlib import Path
import tempfile
import unittest
from hia.tests import node_resource_snapshot_live_pair_current_v2 as current

ROOT=Path(__file__).resolve().parents[2]

class NodeResourceSnapshotLivePairCurrentV2(unittest.TestCase):
    def current_bytes(self):
        rows=[(ROOT/p).read_bytes() for p in current.LOCK_PATHS]
        self.assertEqual({p:current.identity(raw) for p,raw in zip(current.LOCK_PATHS,rows,strict=True)},current.CURRENT)
        return rows

    def old_bytes(self):
        # Reuse the existing V8 W1 immutable workspace fixture, never publish a
        # second copy. The old fuzz bytes are exact immutable historical Git.
        old=(ROOT/current.OLD_WORKSPACE_FIXTURE).read_bytes()
        fuzz=current.git(ROOT,"show",current.OLD_GIT+":"+current.LOCK_PATHS[1])
        self.assertEqual((current.sha(old),current.sha(fuzz)),(current.OLD_WORKSPACE_SHA,current.OLD_FUZZ_SHA))
        return old,fuzz

    def fixture(self):
        t=tempfile.TemporaryDirectory(prefix="trnm-current-node-lock-pair-");self.addCleanup(t.cleanup)
        root=Path(t.name)
        current.git(root,"init","-q","--template=")
        for p in current.LOCK_PATHS:(root/p).parent.mkdir(parents=True)
        def commit(rows):
            for p,raw in zip(current.LOCK_PATHS,rows,strict=True):
                f=root/p
                if f.exists() or f.is_symlink():f.unlink()
                f.write_bytes(raw)
            current.git(root,"add","--",*current.LOCK_PATHS)
            current.git(root,"-c","user.name=Current lock fixture","-c","user.email=fixture@example.invalid",
                        "-c","commit.gpgsign=false","commit","--allow-empty","-qm","Node snapshot lock pair fixture")
        return root,commit

    def test_actual_current_tracked_lock_pair_and_historical_fixture_are_distinct(self):
        r=current.validate_live_lock_pair(ROOT)
        self.assertEqual(r["locks"],current.CURRENT)
        self.assertFalse(r["historical_projection_qualified_by_this_admission"])
        self.assertFalse(r["node_authority_changed"])
        old=current.historical_projection_identity(ROOT)
        self.assertEqual(set(old),{current.HISTORICAL_TEST,current.HISTORICAL_PROJECTION})
        self.assertNotEqual(old[current.HISTORICAL_PROJECTION]["sha256"],current.CURRENT[current.LOCK_PATHS[0]]["sha256"])

    def test_actual_tracked_staged_unstaged_and_unknown_pairs_refuse(self):
        root,commit=self.fixture();new=self.current_bytes();old=self.old_bytes()
        commit(new);self.assertEqual(current.validate_live_lock_pair(root)["locks"],current.CURRENT)
        for i in range(2):
            p=root/current.LOCK_PATHS[i]
            p.write_bytes(old[i])
            with self.assertRaisesRegex(ValueError,"differs from HEAD"):current.validate_live_lock_pair(root)
            # Stage the old bytes, then restore exact new working bytes. The
            # committed file alone still matches but the staged index must refuse.
            current.git(root,"add","--",current.LOCK_PATHS[i]);p.write_bytes(new[i])
            with self.assertRaisesRegex(ValueError,"staged change"):current.validate_live_lock_pair(root)
            current.git(root,"reset","-q","HEAD","--",current.LOCK_PATHS[i])
            self.assertEqual(current.validate_live_lock_pair(root)["locks"],current.CURRENT)
        for rows in ((old[0],new[1]),(new[0],old[1]),old,(new[0]+b"\n",new[1]),(new[0],new[1]+b"\n")):
            commit(rows)
            with self.assertRaisesRegex(ValueError,"unreviewed or mixed"):current.validate_live_lock_pair(root)
        commit(new);self.assertEqual(current.validate_live_lock_pair(root)["locks"],current.CURRENT)

    def test_actual_track_mode_symlink_hardlink_and_missing_lock_refuse(self):
        root,commit=self.fixture();new=self.current_bytes();commit(new)
        for i,path in enumerate(current.LOCK_PATHS):
            p=root/path
            p.chmod(0o755)
            with self.assertRaisesRegex(ValueError,"executable"):current.validate_live_lock_pair(root)
            p.chmod(0o644);p.unlink()
            with self.assertRaises((ValueError,FileNotFoundError)):current.validate_live_lock_pair(root)
            other=root/("external-"+str(i));other.write_bytes(new[i]);p.symlink_to(other)
            with self.assertRaisesRegex(ValueError,"linked"):current.validate_live_lock_pair(root)
            p.unlink();os.link(other,p)
            with self.assertRaisesRegex(ValueError,"linked"):current.validate_live_lock_pair(root)
            p.unlink();p.write_bytes(new[i])
            self.assertEqual(current.validate_live_lock_pair(root)["locks"],current.CURRENT)
        p=root/current.LOCK_PATHS[0];p.chmod(0o755)
        current.git(root,"add","--",current.LOCK_PATHS[0])
        current.git(root,"-c","user.name=Current lock fixture","-c","user.email=fixture@example.invalid","-c","commit.gpgsign=false","commit","-qm","Executable lock mode")
        with self.assertRaisesRegex(ValueError,"regular tracked file"):current.validate_live_lock_pair(root)

if __name__=="__main__":unittest.main()
