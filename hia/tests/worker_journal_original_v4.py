"""Strict current journal capacity source inverse; retained v3 is unchanged."""
from pathlib import Path
from hia.tests import worker_journal_original_v3 as retained

JOURNAL_PATH = retained.JOURNAL_PATH
READER_PATH = 'hia/tests/worker_journal_original_v4.py'
RETAINED_READER_PATH = 'hia/tests/worker_journal_original_v3.py'
RETAINED_READER_PIN = {'bytes': 18231, 'sha256': '08c06b056e3ac6072818b597641ba23356535a1b250c1c9abdad0a4cd2c95719'}
CANDIDATE = {'bytes': 46169, 'sha256': '3010eb4dbaf72407d2329e314a9a81c983908a469aedd49e6d631f1e87990f66'}
PRIOR = {'bytes': 42158, 'sha256': 'd21b7835b49726447edbe40295663e40a314fb52ad967ad3f90b1fdf52814c15'}
ORIGINAL = retained.ORIGINAL
identity = retained.identity
require = retained.require
read_exact_source = retained.read_exact_source
CFG = b'    #[cfg(not(worker_journal_record_capacity_hia))]\n'
SELECTED = b'    #[cfg(worker_journal_record_capacity_hia)]\n    ensure!(\n        trnm_worker_task_state_boundary::journal_record_capacity::count(raw)? <= MAX_LOG_RECORDS,\n        "worker journal record capacity"\n    );\n'
TEST_EXTENT = {'bytes': 3753, 'sha256': '9d535053ded647bec5e74da3dc5b4df4e7d3602e23d6bf3b013b3520cc0c1541'}
TEST_MARKER = b"\n#[cfg(test)]\nmod journal_record_capacity_candidate_tests {"

def recover_previous_worker_journal(raw):
    require(isinstance(raw, bytes) and identity(raw) == CANDIDATE,
            "Unrecognized exact current journal capacity source")
    require(raw.count(CFG) == raw.count(SELECTED) == raw.count(TEST_MARKER) == 1,
            "Exact journal capacity inverse seams differ")
    at = raw.index(TEST_MARKER)
    require(identity(raw[at:]) == TEST_EXTENT, "Journal capacity test extent differs")
    prior = raw[:at].replace(CFG, b"", 1).replace(SELECTED, b"", 1)
    require(identity(prior) == PRIOR == retained.CANDIDATE, "Exact retained v3 journal differs")
    return prior

def _reader_interval(root):
    require(root.is_absolute() and root.resolve(strict=True) == root,
            "Journal capacity root must be canonical")
    require(Path(__file__).resolve() == root / READER_PATH
            and Path(retained.__file__).resolve() == root / RETAINED_READER_PATH,
            "Journal capacity readers belong to another checkout")
    own = read_exact_source(root / READER_PATH)
    old = read_exact_source(root / RETAINED_READER_PATH)
    require(identity(old) == RETAINED_READER_PIN, "Frozen v3 reader differs")
    retained._root_and_retained(root)
    return own, old

def recover_original_worker_journal(raw):
    root = Path(__file__).resolve().parents[2]
    readers = _reader_interval(root)
    previous = recover_previous_worker_journal(raw)
    original = retained.recover_original_worker_journal(previous)
    require(identity(original) == ORIGINAL and _reader_interval(root) == readers,
            "Exact original journal or reader interval differs")
    return original

def original_journal_binding(root):
    root = Path(root)
    readers = _reader_interval(root)
    raw = read_exact_source(root / JOURNAL_PATH)
    previous = recover_previous_worker_journal(raw)
    original = recover_original_worker_journal(raw)
    require(read_exact_source(root / JOURNAL_PATH) == raw and _reader_interval(root) == readers,
            "Current journal capacity source interval changed")
    return {
        "schema": "trnm.worker-journal-original-v4.v1",
        "input": {"path": JOURNAL_PATH, **identity(raw)},
        "previous": {"path": JOURNAL_PATH, **identity(previous)},
        "original": {"path": JOURNAL_PATH, **identity(original)},
        "reader": {"path": READER_PATH, **identity(readers[0])},
        "retained_reader": {"path": RETAINED_READER_PATH, **identity(readers[1])},
        "projection_applied": True,
        "complete_new_to_previous_to_original_source_inverses": True,
        "ordinary_consumer_code_modified": True,
        "functional_change": "optional-native-journal-record-capacity",
        "functional_equivalence_claim": False,
        "native_entries_executed_by_source_reader": False,
    }
