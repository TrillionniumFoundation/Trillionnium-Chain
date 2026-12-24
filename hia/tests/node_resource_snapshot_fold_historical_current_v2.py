"""Frozen public historical snapshot oracle under explicit current pair admission.

No current Node owner or old Rust projection source is modified. The original
test methods execute unchanged; only immutable historical source access and
current live lock admission are supplied by the versioned wrapper.
"""
from __future__ import annotations
from contextlib import contextmanager
import io,json,lzma,os,tarfile,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from hia.tests import node_resource_snapshot_live_pair_current_v2 as current
from hia.tests import test_node_resource_snapshot_fold as original

ROOT=Path(__file__).resolve().parents[2]
ARCHIVE="hia/tests/fixtures/node_resource_snapshot_fold_v2_historical_public_sources.tar.xz"
HISTORICAL_COMMIT="f7dc1ba73ad1354af5aa776a4a715b1ac343eb24"
ARCHIVE_IDENTITY={'bytes': 38660, 'sha256': 'cea38f6193a24089681ba861811bda21b8af7aa545d159bf82d88cf9a90da3b8'}
UNCOMPRESSED_BYTES=225280
HISTORICAL_MEMBERS={'tests/fuzz/Cargo.lock': {'bytes': 35547,
                           'git_blob': '2b646dfb7dba937b3ffc7ea134671d6153ce846e',
                           'sha256': '4d65ac684939fa9f5be14fbcedb019ea0a38498bd1662078fcb316be5f9e2867'},
 'trillionnium/Cargo.lock': {'bytes': 42127,
                             'git_blob': '19530b3bce6b679ae87cb5b92b0578faf781c0b3',
                             'sha256': '86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'},
 'trillionnium/crates/trnm-pon-node/src/error.rs': {'bytes': 37309,
                                                    'git_blob': '0ed566ee09af1666fedebc62e296680fbc0cccb4',
                                                    'sha256': '0f7952a02aca0dfc9d6da3f38e6a1883b7943ad5b9ab94cfef9b4036dd1395fc'},
 'trillionnium/crates/trnm-pon-node/src/lib.rs': {'bytes': 37947,
                                                  'git_blob': '594d06db78ce4d3b3d5c417f6abe3a0a93b3df6b',
                                                  'sha256': 'baafb16f125fda88b09d2342a0b6badb253497742c9a106921e8416e930f108d'},
 'trillionnium/crates/trnm-pon-node/src/resource_owner_v1.rs': {'bytes': 30854,
                                                                'git_blob': 'f4c0784ead57f8c5b60d7df42ebc11381d39cb61',
                                                                'sha256': '8a764d6398e38f36b699b9e036761c755a5ea41472a6488957cc2429243315f1'},
 'trillionnium/crates/trnm-protocol/src/pon_wire.rs': {'bytes': 32654,
                                                       'git_blob': 'a92d02b7e1edd316aba52cb1b2ff8b546e65c03d',
                                                       'sha256': 'ee443e739da946fc023f119e7f3b882f373b3787820295b29b182ef0ee3ef83b'}}

def archive_members(root=ROOT):
    """Read the exact bounded source archive without extracting links or paths."""
    p=Path(root).resolve(strict=True)/ARCHIVE
    packed=current.read_regular(p)
    current.need({"bytes":len(packed),"sha256":current.sha(packed)}==ARCHIVE_IDENTITY,
                 "historical public source archive identity differs")
    decomp=lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
    raw=decomp.decompress(packed,max_length=UNCOMPRESSED_BYTES+1)
    current.need(len(raw)==UNCOMPRESSED_BYTES and decomp.eof and not decomp.unused_data,
                 "historical archive extent or trailing bytes differ")
    result={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:") as tar:
        members=tar.getmembers()
        current.need([m.name for m in members]==sorted(HISTORICAL_MEMBERS),"historical source member roster differs")
        for member in members:
            current.need(member.isfile() and member.type==tarfile.REGTYPE and member.mode==0o644 and
                         member.size==HISTORICAL_MEMBERS[member.name]["bytes"] and not member.linkname,
                         "historical source member metadata differs")
            stream=tar.extractfile(member)
            current.need(stream is not None,"missing historical archive member")
            with stream:payload=stream.read(member.size+1)
            current.need(current.identity(payload)==HISTORICAL_MEMBERS[member.name],
                         "historical public source member hash differs: "+member.name)
            result[member.name]=payload
    return result

@contextmanager
def historical_context():
    """Adapt only the original immutable public source GETs, never process outcomes."""
    current.historical_projection_identity(ROOT)
    members=archive_members(ROOT)
    real_git=original.git_bytes
    real_source=original.exact_source
    with tempfile.TemporaryDirectory(prefix="trnm-historical-snapshot-public-source-") as directory:
        historic=Path(directory)
        for rel,payload in members.items():
            p=historic/rel;p.parent.mkdir(parents=True,exist_ok=True)
            with p.open("xb") as f:f.write(payload)
        def public_git(root,*args):
            # Only these immutable source reads are supplied from the exact
            # public archive. All original Git test commands remain real.
            if len(args)==2 and args[0]=="show" and args[1].startswith(HISTORICAL_COMMIT+":"):
                rel=args[1].split(":",1)[1]
                current.need(rel in members,"unreviewed historical source request")
                return current.read_regular(historic/rel)
            return real_git(root,*args)
        def public_exact_source():
            # The original exact_source function independently checks each
            # historical source hash and performs its original extraction.
            with patch.object(original,"ROOT",historic),patch.object(original,"BASE",historic/"trillionnium/crates/trnm-pon-node/src"):
                return real_source()
        with patch.object(original,"git_bytes",public_git),patch.object(original,"exact_source",public_exact_source), \
                patch.object(original,"validate_live_lock_pair",current.validate_live_lock_pair):
            # Validate the original frozen projected .149 closure with the
            # original reader, against exact public historical workspace bytes.
            projected=original.frozen_oracle_lock()
            current.need(current.sha(projected)==current.HISTORICAL_PROJECTION_SHA,
                         "original projected lock differs under current wrapper")
            yield members

class NodeResourceSnapshotHistoricalCurrentV2(original.NodeResourceSnapshotFold):
    def test_lock_pair_refuses_staged_unstaged_and_committed_mixed_inputs(self):
        before=current.validate_live_lock_pair(ROOT)
        # The original historical control itself deliberately tests its older
        # admitted lock pairs; keep the original validator for those isolated
        # fixture commits. Only its archived historical source GETs are adapted.
        legacy_validator=original.validate_live_lock_pair
        with historical_context():
            with patch.object(original,"validate_live_lock_pair",legacy_validator):
                super().test_lock_pair_refuses_staged_unstaged_and_committed_mixed_inputs()
        self.assertEqual(current.validate_live_lock_pair(ROOT),before)

    def test_actual_original_projection_and_atomic_borrowed_buffers(self):
        before=current.validate_live_lock_pair(ROOT)
        with historical_context():
            # Actual original Rust build and both actual HIA native backends
            # execute the untouched original method body and assertions.
            super().test_actual_original_projection_and_atomic_borrowed_buffers()
        self.assertEqual(current.validate_live_lock_pair(ROOT),before)
        output=os.environ.get("HIA_NODE_RESOURCE_SNAPSHOT_CURRENT_PROOF")
        if output:
            p=Path(output)
            current.need(p.is_absolute() and not p.exists() and not p.is_relative_to(ROOT),
                         "fresh external current snapshot report required")
            raw_path=os.environ.get("HIA_NODE_RESOURCE_SNAPSHOT_PROOF")
            current.need(bool(raw_path),"original projection report is required for current evidence")
            raw=current.read_regular(Path(raw_path))
            value=json.loads(raw)
            current.need(value["owner_invoked"] is False and sorted(value["native_artifacts"])==["direct","selfhost"],
                         "original historical projection scope differs")
            report={"schema":"trnm.node-resource-snapshot-historical-projection-current-admission.v2",
                    "status":"ACTUAL_HISTORICAL_PROJECTION_WITH_CURRENT_PAIR_ADMISSION_PASS",
                    "current_admission":before,"historical_public_source_commit":HISTORICAL_COMMIT,
                    "historical_public_source_archive":ARCHIVE_IDENTITY,"historical_public_source_members":HISTORICAL_MEMBERS,
                    "historical_original_projection_report":current.identity(raw),
                    "original_projection":value,"current_node_owner_invoked":False,
                    "current_patched_serde_projection_executed":False,"production_activation":False,"authority":"HOLD",
                    "production_authority":None,"physical_arm64_qualified":False}
            with p.open("x") as stream:stream.write(json.dumps(report,sort_keys=True,indent=2)+"\n")

if __name__=="__main__":unittest.main()
