"""Strict two-leaf source inverse to the exact retained Worker byte-extent v5 reader."""
from pathlib import Path
from hia.tests import worker_journal_original_v5 as retained

JOURNAL_PATH = retained.JOURNAL_PATH
READER_PATH = 'hia/tests/worker_journal_original_v6.py'
RETAINED_READER_PATH = 'hia/tests/worker_journal_original_v5.py'
RETAINED_READER_PIN = {'bytes': 4461, 'sha256': '7975483389771302965b2be89c08e34e7b2ae13b7ff80166aa4e0fcbaeb21782'}
BLANK = {'active': {'bytes': 55846, 'sha256': '70d4d00f92f3fed579a5a98a0d1ca9042eae0649088a98415c07c75f77366cc1'}, 'previous': {'bytes': 52025, 'sha256': '3acc845529c1bbfa45bd7b18df27b31431c363a733f60a696cba02c3adb423b5'}, 'seams': ((b'#[cfg(not(worker_journal_blank_record_hia))]\n', 1), (b'#[cfg(worker_journal_blank_record_hia)]\npub(crate) fn decode<T: DeserializeOwned>(bytes: &[u8]) -> Result<Vec<T>> {\n    let raw = std::str::from_utf8(bytes)?;\n    let mut records = Vec::new();\n    for line in raw.lines() {\n        if !trnm_worker_task_state_boundary::journal_blank_record::is_blank(line)? {\n            records.push(serde_json::from_str(line).context("invalid worker journal record")?);\n        }\n    }\n    Ok(records)\n}\n\n', 1)), 'test_tail': {'bytes': 3337, 'sha256': 'ec0a25c909a1887ee1184f66fa81b0e01eeb41e288e148692d84a72262e410d5'}, 'test_marker': b'\n#[cfg(test)]\nmod journal_blank_record_candidate_tests {'}
LINE_BREAK = {'active': {'bytes': 52025, 'sha256': '3acc845529c1bbfa45bd7b18df27b31431c363a733f60a696cba02c3adb423b5'}, 'previous': {'bytes': 49023, 'sha256': '06730bb3af941a3b87971c89e6c492ed1d2c76ea8c3d50caa2aa3d805a86b5fd'}, 'seams': ((b'    #[cfg(not(worker_journal_append_line_break_hia))]\n', 1), (b'    #[cfg(worker_journal_append_line_break_hia)]\n    ensure!(\n        !trnm_worker_task_state_boundary::journal_append_line_break::has_break(line)?,\n        "one complete JSON record is required"\n    );\n', 1)), 'test_tail': {'bytes': 2745, 'sha256': 'ad413d4ee94be74d5a32ab6f6ad53bfe16a269ac297babc540f0f281f3bed4ee'}, 'test_marker': b'\n#[cfg(test)]\nmod journal_append_line_break_candidate_tests {'}
CANDIDATE = BLANK["active"]
INTERMEDIATE = BLANK["previous"]
PRIOR = LINE_BREAK["previous"]
ORIGINAL = retained.ORIGINAL
identity = retained.identity
require = retained.require
read_exact_source = retained.read_exact_source

def _recover(raw,recipe):
    require(isinstance(raw,bytes) and identity(raw)==recipe["active"], "Exact declared journal stage differs")
    marker=recipe["test_marker"]
    require(raw.count(marker)==1,"Declared journal test marker differs")
    at=raw.index(marker)
    require(identity(raw[at:])==recipe["test_tail"],"Exact declared journal test extent differs")
    previous=raw[:at]
    for seam,count in recipe["seams"]:
        require(previous.count(seam)==count,"Declared exact journal inverse seam differs")
        previous=previous.replace(seam,b"",count)
    require(identity(previous)==recipe["previous"],"Exact previous journal source differs")
    return previous

def recover_previous_worker_journal(raw):
    require(isinstance(raw,bytes) and identity(raw)==CANDIDATE,"Unrecognized exact current journal line-break and blank-record source")
    intermediate=_recover(raw,BLANK)
    require(identity(intermediate)==INTERMEDIATE==LINE_BREAK["active"],"Exact line-break intermediate differs")
    previous=_recover(intermediate,LINE_BREAK)
    require(identity(previous)==PRIOR==retained.CANDIDATE,"Exact retained v5 journal differs")
    return previous

def _reader_interval(root):
    require(root.is_absolute() and root.resolve(strict=True)==root,"Journal joint source root must be canonical")
    require(Path(__file__).resolve()==root/READER_PATH and Path(retained.__file__).resolve()==root/RETAINED_READER_PATH,
            "Journal joint source readers belong to another checkout")
    own=read_exact_source(root/READER_PATH);old=read_exact_source(root/RETAINED_READER_PATH)
    require(identity(old)==RETAINED_READER_PIN,"Frozen v5 source reader differs")
    retained._reader_interval(root)
    return own,old

def recover_original_worker_journal(raw):
    root=Path(__file__).resolve().parents[2]
    readers=_reader_interval(root)
    previous=recover_previous_worker_journal(raw)
    original=retained.recover_original_worker_journal(previous)
    require(identity(original)==ORIGINAL and _reader_interval(root)==readers,"Exact original journal or reader interval differs")
    return original

def original_journal_binding(root):
    root=Path(root);readers=_reader_interval(root);raw=read_exact_source(root/JOURNAL_PATH)
    previous=recover_previous_worker_journal(raw)
    original=recover_original_worker_journal(raw)
    require(read_exact_source(root/JOURNAL_PATH)==raw and _reader_interval(root)==readers,"Joint journal source interval changed")
    return {
        "schema":"trnm.worker-journal-original-v6.v1",
        "input":{"path":JOURNAL_PATH,**identity(raw)},
        "intermediate":{"path":JOURNAL_PATH,**INTERMEDIATE},
        "previous":{"path":JOURNAL_PATH,**identity(previous)},
        "original":{"path":JOURNAL_PATH,**identity(original)},
        "reader":{"path":READER_PATH,**identity(readers[0])},
        "retained_reader":{"path":RETAINED_READER_PATH,**identity(readers[1])},
        "projection_applied":True,
        "complete_new_to_previous_to_original_source_inverses":True,
        "ordinary_consumer_code_modified":True,
        "functional_change":"optional-native-journal-line-break-and-blank-record",
        "functional_equivalence_claim":False,
        "native_entries_executed_by_source_reader":False,
    }
