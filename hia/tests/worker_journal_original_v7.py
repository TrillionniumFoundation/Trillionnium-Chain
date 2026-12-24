"""Strict framing source inverse to the exact retained Worker joint v6 reader."""
from pathlib import Path
from hia.tests import worker_journal_original_v6 as retained

JOURNAL_PATH=retained.JOURNAL_PATH
READER_PATH="hia/tests/worker_journal_original_v7.py"
RETAINED_READER_PATH="hia/tests/worker_journal_original_v6.py"
RETAINED_READER_PIN={'bytes': 5604, 'sha256': '4fe416395e84a66b86f405bcb24fbcbcbc652a11de18d5957f0a66cd7148c815'}
CANDIDATE={'bytes': 58857, 'sha256': '2295c6cc277365b04a67c67642097c532dd547b579a615fbe75f96c5c9bf7621'}
PRIOR={'bytes': 55846, 'sha256': '70d4d00f92f3fed579a5a98a0d1ca9042eae0649088a98415c07c75f77366cc1'}
TEST_MARKER=b'\n#[cfg(test)]\nmod journal_read_framing_candidate_tests {'
TEST_TAIL={'bytes': 2770, 'sha256': '991023525401cc9374fe2da886d15aeaf6bab63373571a599f45fde6a7513c5f'}
SEAMS=(b'    #[cfg(not(worker_journal_read_framing_hia))]\n', b'    #[cfg(worker_journal_read_framing_hia)]\n    ensure!(\n        trnm_worker_task_state_boundary::journal_read_framing::is_complete(&bytes)?,\n        "incomplete worker journal record"\n    );\n')
ORIGINAL=retained.ORIGINAL
identity=retained.identity
require=retained.require
read_exact_source=retained.read_exact_source

def recover_previous_worker_journal(raw):
    require(isinstance(raw,bytes) and identity(raw)==CANDIDATE,"Unrecognized exact current journal read-framing source")
    require(raw.count(TEST_MARKER)==1,"Exact framing test marker differs")
    at=raw.index(TEST_MARKER)
    require(identity(raw[at:])==TEST_TAIL,"Exact framing test extent differs")
    prior=raw[:at]
    for seam in SEAMS:
        require(prior.count(seam)==1,"Exact framing inverse seam differs")
        prior=prior.replace(seam,b"",1)
    require(identity(prior)==PRIOR==retained.CANDIDATE,"Exact retained joint reader source differs")
    return prior

def _reader_interval(root):
    require(root.is_absolute() and root.resolve(strict=True)==root,"Journal framing source root must be canonical")
    require(Path(__file__).resolve()==root/READER_PATH and Path(retained.__file__).resolve()==root/RETAINED_READER_PATH,
            "Journal framing source readers belong to another checkout")
    own=read_exact_source(root/READER_PATH);old=read_exact_source(root/RETAINED_READER_PATH)
    require(identity(old)==RETAINED_READER_PIN,"Frozen v6 source reader differs")
    retained._reader_interval(root)
    return own,old

def recover_original_worker_journal(raw):
    root=Path(__file__).resolve().parents[2]
    readers=_reader_interval(root)
    prior=recover_previous_worker_journal(raw)
    original=retained.recover_original_worker_journal(prior)
    require(identity(original)==ORIGINAL and _reader_interval(root)==readers,"Exact original journal or reader interval differs")
    return original

def original_journal_binding(root):
    root=Path(root);readers=_reader_interval(root);raw=read_exact_source(root/JOURNAL_PATH)
    prior=recover_previous_worker_journal(raw)
    original=recover_original_worker_journal(raw)
    require(read_exact_source(root/JOURNAL_PATH)==raw and _reader_interval(root)==readers,"Framing journal source interval changed")
    return {"schema":"trnm.worker-journal-original-v7.v1",
            "input":{"path":JOURNAL_PATH,**identity(raw)},
            "previous":{"path":JOURNAL_PATH,**identity(prior)},
            "original":{"path":JOURNAL_PATH,**identity(original)},
            "reader":{"path":READER_PATH,**identity(readers[0])},
            "retained_reader":{"path":RETAINED_READER_PATH,**identity(readers[1])},
            "projection_applied":True,"complete_new_to_previous_to_original_source_inverses":True,
            "ordinary_consumer_code_modified":True,"functional_change":"optional-native-journal-read-framing",
            "functional_equivalence_claim":False,"native_entries_executed_by_source_reader":False}
