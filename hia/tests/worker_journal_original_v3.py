"""Exact source provenance for the task-identity journal lock repair.

This adapter recovers retained source bytes. It does not assert functional
equivalence and never executes the repaired Rust implementation.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat

from hia.tests import worker_journal_original_v2 as retained

JOURNAL_PATH = "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
READER_PATH = "hia/tests/worker_journal_original_v3.py"
RETAINED_READER_PATH = "hia/tests/worker_journal_original_v2.py"
RETAINED_READER_PIN = {
    "bytes": 5548,
    "sha256": "ad1c489432e54c57377ec08892dc1952bda929bc211122512e3d01c3af84d24f",
}
SCHEMA = "trnm.worker-journal-original-v3.v1"
PRIOR = {
    "bytes": 17316,
    "sha256": "ad9d72872e44e5a04a84581584eed4506f0ddd2429716689c57f7a975385facc",
}
ORIGINAL = {
    "bytes": 11258,
    "sha256": "7a9cb50d12fdfbffcf990cb8cbd896e4c1888d60226a64f9c0681bca47193d08",
}
INPUT_STATE = "EXACT_JOURNAL_REPAIR_BOUND"
CANDIDATE = {'bytes': 42158, 'sha256': 'd21b7835b49726447edbe40295663e40a314fb52ad967ad3f90b1fdf52814c15'}
OUTER_INVERSE = {'source': {'bytes': 42158, 'sha256': 'd21b7835b49726447edbe40295663e40a314fb52ad967ad3f90b1fdf52814c15'}, 'target': {'bytes': 17316, 'sha256': 'ad9d72872e44e5a04a84581584eed4506f0ddd2429716689c57f7a975385facc'}, 'edits': [{'offset': 9343, 'remove': {'bytes': 11985, 'sha256': 'bd25c6f147ba9a9dff4c88feaffed66df675ce2f88f67f9f74165d0e980dfb0a'}, 'insert_hex': '2f2f204f6e6c79207461736b206964656e7469746965732075736520746869732073706c69742e2047656e65726963206a6f75726e616c207265706c6163656d656e742072656d61696e7320756e6368616e6765642e0a2f2f2046696c6520646174612c2072656e616d652c206e616d65642d696e6f64652076616c69646174696f6e20616e642074686520706172656e742064657363726970746f72206172652070726570617265640a2f2f207768696c652074686520736e617073686f74206c6f636b2069732068656c642e2041207375636365737366756c204944207374696c6c20726571756972657320697473206f776e2066696e616c0a2f2f206469726563746f72792073796e632e2054686520707269766174652063616c6c6261636b206769766573207465737473206120636f6e74726f6c6c656420636f6d706c6574696f6e20706f696e742e0a666e2077726974655f7461736b5f6964656e746974795f736e617073686f743c463e280a20202020706174683a2026506174682c0a2020202062797465733a20265b75385d2c0a2020202067756172643a2046696c652c0a2020202073796e635f6469726563746f72793a20462c0a29202d3e20526573756c743c28293e0a77686572650a20202020463a20466e4f6e6365282646696c6529202d3e207374643a3a696f3a3a526573756c743c28293e2c0a7b0a202020206c65742062617365203d20706174680a20202020202020202e66696c655f6e616d6528290a20202020202020202e6f6b5f6f725f656c7365287c7c20616e79686f772128226a6f75726e616c2066696c656e616d652072657175697265642229293f3b0a202020206c6574206d75742072616e646f6d203d205b305f75383b2031365d3b0a2020202067657472616e646f6d3a3a66696c6c28266d75742072616e646f6d292e6d61705f657272287c6572726f727c20616e79686f77212822736e617073686f7420656e74726f70793a207b6572726f727d2229293f3b0a202020206c6574206d75742074656d706f726172795f6e616d65203d207374643a3a6666693a3a4f73537472696e673a3a66726f6d28222e22293b0a2020202074656d706f726172795f6e616d652e707573682862617365293b0a2020202074656d706f726172795f6e616d652e7075736828666f726d61742128222e7b7d2e746d70222c206865783a3a656e636f64652872616e646f6d2929293b0a202020206c65742074656d706f72617279203d20706172656e742870617468292e6a6f696e2874656d706f726172795f6e616d65293b0a202020206c6574206d7574206f7074696f6e73203d204f70656e4f7074696f6e733a3a6e657728293b0a202020206f7074696f6e732e77726974652874727565292e6372656174655f6e65772874727565293b0a20202020235b63666728756e6978295d0a202020207b0a2020202020202020757365207374643a3a6f733a3a756e69783a3a66733a3a4f70656e4f7074696f6e734578743b0a20202020202020206f7074696f6e730a2020202020202020202020202e6d6f646528306f363030290a2020202020202020202020202e637573746f6d5f666c616773287275737469783a3a66733a3a4f466c6167733a3a4e4f464f4c4c4f572e62697473282920617320693332293b0a202020207d0a202020206c6574206d75742066696c65203d206f7074696f6e732e6f70656e282674656d706f72617279293f3b0a202020206c6574206d75742072656e616d6564203d2066616c73653b0a202020206c6574207072657061726564203d20287c7c202d3e20526573756c743c46696c653e207b0a202020202020202066696c652e77726974655f616c6c286279746573293f3b0a202020202020202066696c652e73796e635f616c6c28293f3b0a2020202020202020636865636b5f6e616d65645f66696c65282674656d706f726172792c202666696c65293f3b0a202020202020202066733a3a72656e616d65282674656d706f726172792c2070617468293f3b0a202020202020202072656e616d6564203d20747275653b0a2020202020202020636865636b5f6e616d65645f66696c6528706174682c202666696c65293f3b0a20202020202020204f6b2846696c653a3a6f70656e28706172656e74287061746829293f290a202020207d2928293b0a202020206d61746368207072657061726564207b0a20202020202020204f6b286469726563746f727929203d3e207b0a20202020202020202020202064726f70286775617264293b0a20202020202020202020202073796e635f6469726563746f727928266469726563746f7279292e6d61705f65727228616e79686f773a3a4572726f723a3a66726f6d290a20202020202020207d0a2020202020202020457272286572726f7229203d3e207b0a2020202020202020202020202f2f204f6e6c7920616e20756e72656e616d65642074656d706f726172792070617468206973207374696c6c206f75727320746f20636c65616e2075702e0a2020202020202020202020206966202172656e616d6564207b0a202020202020202020202020202020206c6574205f203d2066733a3a72656d6f76655f66696c65282674656d706f72617279293b0a2020202020202020202020207d0a202020202020202020202020457272286572726f72290a20202020202020207d0a202020207d0a7d0a0a7075622863726174652920666e206e6578745f7461736b5f696428706174683a20265061746829202d3e20526573756c743c7536343e207b0a202020206e6578745f7461736b5f69645f776974685f6469726563746f72795f73796e6328706174682c2046696c653a3a73796e635f616c6c290a7d0a0a666e206e6578745f7461736b5f69645f776974685f6469726563746f72795f73796e633c463e28706174683a2026506174682c2073796e635f6469726563746f72793a204629202d3e20526573756c743c7536343e0a77686572650a20202020463a20466e4f6e6365282646696c6529202d3e207374643a3a696f3a3a526573756c743c28293e2c0a7b0a202020206c6574206775617264203d206c6f636b5f736e617073686f742870617468293f3b0a202020206c6574207374617465203d206d61746368206f70656e5f726567756c617228706174682c2066616c73652c2066616c736529207b0a20202020202020204f6b286d75742066696c6529203d3e207b0a202020202020202020202020656e7375726521280a2020202020202020202020202020202066696c652e6d6574616461746128293f2e6c656e2829203c3d20343039362c0a2020202020202020202020202020202022776f726b6572207461736b2073746174652062797465206361706163697479220a202020202020202020202020293b0a2020202020202020202020206c6574206d7574206279746573203d205665633a3a6e657728293b0a202020202020202020202020526561643a3a62795f72656628266d75742066696c65292e74616b652834303937292e726561645f746f5f656e6428266d7574206279746573293f3b0a202020202020202020202020656e73757265212862797465732e6c656e2829203c3d20343039362c2022776f726b6572207461736b207374617465206279746520636170616369747922293b0a202020202020202020202020636865636b5f6e616d65645f66696c6528706174682c202666696c65293f3b0a20202020202020202020202073657264655f6a736f6e3a3a66726f6d5f736c6963653a3a3c63726174653a3a576f726b657253746174653e28266279746573293f0a20202020202020207d0a2020202020202020457272286572726f72290a2020202020202020202020206966206572726f720a202020202020202020202020202020202e646f776e636173745f7265663a3a3c7374643a3a696f3a3a4572726f723e28290a202020202020202020202020202020202e69735f736f6d655f616e64287c696f7c20696f2e6b696e642829203d3d207374643a3a696f3a3a4572726f724b696e643a3a4e6f74466f756e6429203d3e0a20202020202020207b0a20202020202020202020202063726174653a3a576f726b65725374617465207b206c6173745f7461736b5f69643a2031303030207d0a20202020202020207d0a2020202020202020457272286572726f7229203d3e2072657475726e20457272286572726f72292c0a202020207d3b0a20202020235b63666728776f726b65725f7461736b5f73746174655f686961295d0a202020207b0a20202020202020207573652074726e6d5f776f726b65725f7461736b5f73746174655f626f756e646172793a3a416476616e63654572726f723b0a0a20202020202020206c657420616476616e636564203d2074726e6d5f776f726b65725f7461736b5f73746174655f626f756e646172793a3a616476616e63652873746174652e6c6173745f7461736b5f6964290a2020202020202020202020202e6f6b5f6f725f656c7365287c7c20616e79686f772128226e617469766520776f726b6572207461736b2073746174652070726f66696c6520756e617661696c61626c652229293f0a2020202020202020202020202e6d61705f657272287c6572726f727c206d61746368206572726f72207b0a20202020202020202020202020202020416476616e63654572726f723a3a457868617573746564203d3e20616e79686f77212822776f726b6572207461736b206964656e746974792065786861757374656422292c0a20202020202020202020202020202020416476616e63654572726f723a3a496e76616c6964526573706f6e7365203d3e20616e79686f77212822696e76616c6964206e617469766520776f726b6572207461736b207374617465206f757470757422292c0a2020202020202020202020207d293f3b0a202020202020202077726974655f7461736b5f6964656e746974795f736e617073686f7428706174682c20616476616e6365642e6a736f6e28292c2067756172642c2073796e635f6469726563746f7279293f3b0a20202020202020204f6b28616476616e6365642e6964656e746974792829290a202020207d0a20202020235b636667286e6f7428776f726b65725f7461736b5f73746174655f68696129295d0a202020207b0a20202020202020206c6574206d7574207374617465203d2073746174653b0a202020202020202073746174652e6c6173745f7461736b5f6964203d2073746174650a2020202020202020202020202e6c6173745f7461736b5f69640a2020202020202020202020202e636865636b65645f6164642831290a2020202020202020202020202e6f6b5f6f725f656c7365287c7c20616e79686f77212822776f726b6572207461736b206964656e74697479206578686175737465642229293f3b0a20202020202020206c6574206d7574206279746573203d2073657264655f6a736f6e3a3a746f5f7665635f70726574747928267374617465293f3b0a202020202020202062797465732e707573682862275c6e27293b0a202020202020202077726974655f7461736b5f6964656e746974795f736e617073686f7428706174682c202662797465732c2067756172642c2073796e635f6469726563746f7279293f3b0a20202020202020204f6b2873746174652e6c6173745f7461736b5f6964290a202020207d0a7d0a0a'}, {'offset': 25126, 'remove': {'bytes': 17032, 'sha256': '0ba45475e4f6c9cab55f7270a7e5f57a32c1182caa49de77bcf1c66fabc4b25c'}, 'insert_hex': ''}], 'unchanged': [{'offset': 0, 'bytes': 9343, 'sha256': 'dbd0beae2f3b4bd910a48a6c2cf140432bca0b41e4d5840cbb53bc9b730abee0'}, {'offset': 21328, 'bytes': 3798, 'sha256': '7a2b0b344003773e60cdb80d960b42f1eff62fdd78b15af13dbaca9d2b899284'}, {'offset': 42158, 'bytes': 0, 'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'}]}
ADDED_TESTS = (
    "worker_journal::task_identity_optimistic_commit_tests::blocked_data_sync_allows_a_later_commit_and_recomputes_the_stale_identity",
    "worker_journal::task_identity_optimistic_commit_tests::failed_data_sync_leaves_absent_or_existing_state_unchanged",
    "worker_journal::task_identity_optimistic_commit_tests::directory_sync_error_retains_the_published_target_and_releases_ownership",
    "worker_journal::task_identity_optimistic_commit_tests::replaced_snapshot_lock_inode_is_refused_before_publication",
    "worker_journal::task_identity_optimistic_commit_tests::state_recheck_requires_exact_bytes_and_the_original_inode",
    "worker_journal::task_identity_optimistic_commit_tests::prepublication_cleanup_does_not_unlink_a_replacement_temporary",
    "worker_journal::task_identity_optimistic_commit_tests::one_wait_budget_spans_acquisitions_rechecks_and_every_conflict_retry",
)


def identity(raw: bytes) -> dict[str, int | str]:
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def require(value: bool, message: str) -> None:
    if not value:
        raise ValueError(message)


def read_exact_source(path: Path) -> bytes:
    path = Path(os.path.abspath(path))
    require(path.resolve(strict=True) == path, "Aliased journal v3 source path")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                "Journal v3 source must be an unaliased regular file")
        raw = stream.read()
        after = os.fstat(stream.fileno())
        named = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
              "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, key) == getattr(after, key) == getattr(named, key)
                for key in fields) and len(raw) == before.st_size,
            "Journal v3 source changed during its descriptor-bound read")
    require(path.resolve(strict=True) == path, "Journal v3 source path changed")
    return raw


def _root_and_retained(root: Path):
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root,
            "Journal v3 root must be canonical")
    own = Path(os.path.abspath(__file__))
    prior = Path(os.path.abspath(retained.__file__))
    require(own == root / READER_PATH and prior == root / RETAINED_READER_PATH,
            "Journal source readers belong to another checkout")
    own_raw = read_exact_source(own)
    prior_raw = read_exact_source(prior)
    require(identity(prior_raw) == RETAINED_READER_PIN
            and retained.CANDIDATE == PRIOR and retained.ORIGINAL == ORIGINAL,
            "Retained exact v2 reader or complete-source identities changed")
    return own_raw, prior_raw


def _bound():
    require(INPUT_STATE == "EXACT_JOURNAL_REPAIR_BOUND"
            and isinstance(CANDIDATE, dict) and set(CANDIDATE) == {"bytes", "sha256"}
            and type(CANDIDATE["bytes"]) is int and CANDIDATE["bytes"] > PRIOR["bytes"]
            and isinstance(CANDIDATE["sha256"], str)
            and len(CANDIDATE["sha256"]) == 64
            and all(c in "0123456789abcdef" for c in CANDIDATE["sha256"]),
            "Actual journal repair source is not bound")
    require(isinstance(OUTER_INVERSE, dict)
            and set(OUTER_INVERSE) == {"source", "target", "edits", "unchanged"}
            and OUTER_INVERSE["source"] == CANDIDATE
            and OUTER_INVERSE["target"] == PRIOR,
            "Actual complete-source inverse is not bound")
    require(isinstance(ADDED_TESTS, tuple) and len(ADDED_TESTS) == 7
            and len(set(ADDED_TESTS)) == 7,
            "Actual seven-test repair roster is not bound")


def recover_previous_worker_journal(raw: bytes) -> bytes:
    """Accept only the repaired whole file and recover all retained bytes."""
    _bound()
    require(isinstance(raw, bytes) and identity(raw) == CANDIDATE,
            "Unrecognized complete repaired journal source")
    edits, unchanged = OUTER_INVERSE["edits"], OUTER_INVERSE["unchanged"]
    require(isinstance(edits, list) and len(edits) == 2
            and isinstance(unchanged, list),
            "Journal repair must have its two explicit inverse regions")
    pieces, observed, cursor = [], [], 0
    for edit in edits:
        require(isinstance(edit, dict)
                and set(edit) == {"offset", "remove", "insert_hex"}
                and type(edit["offset"]) is int,
                "Journal inverse edit shape differs")
        at = edit["offset"]
        removed = edit["remove"]
        require(isinstance(removed, dict) and set(removed) == {"bytes", "sha256"}
                and type(removed["bytes"]) is int and removed["bytes"] > 0
                and isinstance(edit["insert_hex"], str)
                and len(edit["insert_hex"]) % 2 == 0
                and all(c in "0123456789abcdef" for c in edit["insert_hex"]),
                "Journal inverse edit encoding differs")
        inserted = bytes.fromhex(edit["insert_hex"])
        require(cursor <= at <= len(raw) and at + removed["bytes"] <= len(raw)
                and identity(raw[at:at + removed["bytes"]]) == removed,
                "Journal inverse changed region differs")
        saved = raw[cursor:at]
        observed.append({"offset": cursor, **identity(saved)})
        pieces.extend((saved, inserted))
        cursor = at + removed["bytes"]
    saved = raw[cursor:]
    observed.append({"offset": cursor, **identity(saved)})
    require(observed == unchanged, "Journal inverse retained regions differ")
    pieces.append(saved)
    previous = b"".join(pieces)
    require(identity(previous) == PRIOR, "Complete retained 17316-byte journal differs")
    return previous


def recover_original_worker_journal(raw: bytes) -> bytes:
    root = Path(os.path.abspath(__file__)).parents[2]
    readers = _root_and_retained(root)
    previous = recover_previous_worker_journal(raw)
    original = retained.recover_original_worker_journal(previous)
    require(identity(original) == ORIGINAL, "Complete original 11258-byte journal differs")
    require(_root_and_retained(root) == readers, "Journal source readers changed")
    return original


def read_original_journal(path: Path) -> bytes:
    return recover_original_worker_journal(read_exact_source(path))


def original_journal_binding(root: Path) -> dict:
    """Report exact provenance and explicitly identify the functional repair."""
    root = Path(root)
    readers = _root_and_retained(root)
    raw = read_exact_source(root / JOURNAL_PATH)
    previous = recover_previous_worker_journal(raw)
    original = retained.recover_original_worker_journal(previous)
    require(identity(original) == ORIGINAL, "Complete original journal recovery differs")
    require(read_exact_source(root / JOURNAL_PATH) == raw
            and _root_and_retained(root) == readers,
            "Journal repair source interval changed")
    return {
        "schema": SCHEMA,
        "input": {"path": JOURNAL_PATH, **identity(raw)},
        "previous": {"path": JOURNAL_PATH, **identity(previous)},
        "original": {"path": JOURNAL_PATH, **identity(original)},
        "reader": {"path": READER_PATH, **identity(readers[0])},
        "retained_reader": {"path": RETAINED_READER_PATH, **identity(readers[1])},
        "projection_applied": True,
        "only_declared_complete_source_versions": True,
        "complete_new_to_previous_to_original_source_inverses": True,
        "ordinary_consumer_code_modified": True,
        "functional_change": "task-identity-lock-publication-repair",
        "functional_equivalence_claim": False,
        "added_test_roster": list(ADDED_TESTS),
        "source_interval_unchanged": True,
        "tests_executed_by_source_reader": 0,
        "native_entries_executed_by_source_reader": False,
    }
