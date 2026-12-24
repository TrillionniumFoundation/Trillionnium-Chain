"""Strict versioned current thirty-member clock audit admission controls."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from hia.platform.worker_clock import preflight as retained
from hia.platform.worker_profiles_successor_v5 import clock_preflight_v2 as current

ROOT=Path(__file__).resolve().parents[2]

class CurrentNamedClockWorkspace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.observed=current.capture_roster(ROOT)

    def setUp(self):
        temporary=tempfile.TemporaryDirectory(prefix="trnm-clock-workspace-v2-")
        self.addCleanup(temporary.cleanup)
        self.fixture=Path(temporary.name)
        for name in self.observed["source"]:
            dst=self.fixture/name;dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/name,dst)

    def test_exact_one_member_transition_and_old_capsule_refuses_current(self):
        actual=current.capture_roster(self.fixture)
        self.assertEqual(len(actual["packages"]),30)
        self.assertEqual(actual["packages"],self.observed["packages"])
        previous=json.loads((ROOT/current.PREVIOUS_ROSTER).read_bytes())
        self.assertEqual(actual["roster"]["packages"], sorted(previous["packages"]+[current.REVIEWED_ADDED_PACKAGE],key=lambda row:row["name"]))
        with self.assertRaisesRegex(ValueError,"Named portability inventory differs"):
            retained.capture_roster(self.fixture)

    def test_missing_or_duplicate_bridge_inventory_refused(self):
        path=self.fixture/"config/portability-inventory-v1.json"
        original=json.loads(path.read_bytes())
        bridge=current.REVIEWED_ADDED_PACKAGE["name"]
        row=next(item for item in original["packages"] if item["package"]==bridge)
        for packages in ([item for item in original["packages"] if item!=row],original["packages"]+[row]):
            with self.subTest(packages=len(packages)):
                path.write_text(json.dumps({**original,"packages":packages}))
                with self.assertRaisesRegex(ValueError,"Named portability inventory differs"):
                    current.capture_roster(self.fixture)

    def test_workspace_omission_refused(self):
        path=self.fixture/"trillionnium/Cargo.toml"
        text=path.read_text()
        old='"crates/trnm-pq-public-verify-bridge",'
        self.assertEqual(text.count(old),1)
        path.write_text(text.replace(old,""))
        with self.assertRaisesRegex(ValueError,"Named Cargo workspace differs"):
            current.capture_roster(self.fixture)

    def test_package_version_refused(self):
        path=self.fixture/(current.REVIEWED_ADDED_PACKAGE["path"]+"/Cargo.toml")
        text=path.read_text()
        self.assertIn('version = "0.1.0"',text)
        path.write_text(text.replace('version = "0.1.0"','version = "0.1.1"',1))
        with self.assertRaisesRegex(ValueError,"Cargo package name or version differs"):
            current.capture_roster(self.fixture)

    def test_old_capsule_bytes_refused(self):
        for name in (current.PREVIOUS_ROSTER,current.PREVIOUS_HELPER):
            path=self.fixture/name
            raw=path.read_bytes()
            path.write_bytes(raw+b"\n")
            try:
                with self.assertRaisesRegex(ValueError,"Retained 29-member clock capsule changed"):
                    current.capture_roster(self.fixture)
            finally:
                path.write_bytes(raw)

    def test_current_roster_relabel_refused(self):
        path=self.fixture/current.ROSTER
        value=json.loads(path.read_bytes());value["source_commit"]="0"*40
        path.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError,"Versioned clock workspace roster changed"):
            current.capture_roster(self.fixture)

    def test_current_helper_bytes_refused(self):
        path=self.fixture/current.HELPER
        path.write_bytes(path.read_bytes()+b"\n")
        with self.assertRaisesRegex(ValueError,"Executing clock audit helper differs"):
            current.capture_roster(self.fixture)
