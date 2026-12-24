"""Strict current journal byte-extent inverse; the record-capacity v4 reader remains frozen."""
from pathlib import Path
from hia.tests import worker_journal_original_v4 as retained

JOURNAL_PATH = retained.JOURNAL_PATH
READER_PATH = 'hia/tests/worker_journal_original_v5.py'
RETAINED_READER_PATH = 'hia/tests/worker_journal_original_v4.py'
RETAINED_READER_PIN = {'bytes': 4049, 'sha256': '8fab3f5c879146258fe812d244ba51f7f9fd305c6b5b910042aec62010c10901'}
CANDIDATE = {'bytes': 49023, 'sha256': '06730bb3af941a3b87971c89e6c492ed1d2c76ea8c3d50caa2aa3d805a86b5fd'}
PRIOR = {'bytes': 46169, 'sha256': '3010eb4dbaf72407d2329e314a9a81c983908a469aedd49e6d631f1e87990f66'}
ORIGINAL = retained.ORIGINAL
identity = retained.identity
require = retained.require
read_exact_source = retained.read_exact_source
SEAMS = ((b'#[cfg(worker_journal_byte_extent_hia)]\nfn enforce_journal_byte_extent(left: usize, right: usize) -> Result<()> {\n    trnm_worker_task_state_boundary::journal_byte_extent::check(left, right)\n        .map_err(anyhow::Error::from)\n}\n\n', 1), (b'        #[cfg(not(worker_journal_byte_extent_hia))]\n', 2), (b'    #[cfg(not(worker_journal_byte_extent_hia))]\n', 2), (b'    #[cfg(worker_journal_byte_extent_hia)]\n    enforce_journal_byte_extent(bytes.len(), line.len())?;\n', 1), (b'        #[cfg(worker_journal_byte_extent_hia)]\n        enforce_journal_byte_extent(bytes.len(), encoded.len())?;\n', 1))
TEST_EXTENT = {'bytes': 2208, 'sha256': '9341d2008ce0306f0cfa8ae96d35dd810357a12632af3ddeadc59ee0402f38ce'}
TEST_MARKER = b'\n#[cfg(test)]\nmod journal_byte_extent_candidate_tests {'

def recover_previous_worker_journal(raw):
    require(isinstance(raw, bytes) and identity(raw) == CANDIDATE,
            "Unrecognized exact current journal byte-extent source")
    require(raw.count(TEST_MARKER) == 1, "Journal byte-extent test marker differs")
    at = raw.index(TEST_MARKER)
    require(identity(raw[at:]) == TEST_EXTENT, "Journal byte-extent test extent differs")
    prior = raw[:at]
    for seam,count in SEAMS:
        require(prior.count(seam) == count, "Exact journal byte-extent inverse seam differs")
        prior = prior.replace(seam,b"",count)
    require(identity(prior) == PRIOR == retained.CANDIDATE, "Exact retained v4 journal differs")
    return prior

def _reader_interval(root):
    require(root.is_absolute() and root.resolve(strict=True) == root,
            "Journal byte-extent root must be canonical")
    require(Path(__file__).resolve() == root / READER_PATH
            and Path(retained.__file__).resolve() == root / RETAINED_READER_PATH,
            "Journal byte-extent readers belong to another checkout")
    own = read_exact_source(root / READER_PATH)
    old = read_exact_source(root / RETAINED_READER_PATH)
    require(identity(old) == RETAINED_READER_PIN, "Frozen v4 reader differs")
    retained._reader_interval(root)
    return own,old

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
            "Current journal byte-extent source interval changed")
    return {
        "schema": "trnm.worker-journal-original-v5.v1",
        "input": {"path": JOURNAL_PATH, **identity(raw)},
        "previous": {"path": JOURNAL_PATH, **identity(previous)},
        "original": {"path": JOURNAL_PATH, **identity(original)},
        "reader": {"path": READER_PATH, **identity(readers[0])},
        "retained_reader": {"path": RETAINED_READER_PATH, **identity(readers[1])},
        "projection_applied": True,
        "complete_new_to_previous_to_original_source_inverses": True,
        "ordinary_consumer_code_modified": True,
        "functional_change": "optional-native-journal-byte-extent",
        "functional_equivalence_claim": False,
        "native_entries_executed_by_source_reader": False,
    }
