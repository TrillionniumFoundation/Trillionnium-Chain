"""Recover exact retained Ack classifier bytes through a closed consumer edit.

The original whole module, classifier and active process caller retain their
identities. Only one declared cfg/rename and two exact selected blocks are
removed. Any other change, including to old tests or receipt helpers, refuses.
"""
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FLUSH = "trillionnium/crates/trnm-worker-agent/src/flush_submission.rs"
ORIGINAL_SHA256 = "e1b9368369be4db59dc688bcc56f6af6bf4db78550aaf810d2725bfbe51c005c"
PUBLICATION_ORIGINAL_SHA256 = "c5e7051f654e5b838c41302c17fbaf56df69602d6dd6cf1d8b865f6daffd5884"
PUBLICATION_ORIGINAL_COMMIT = "f913e396262fade6748c4c45823d9cef9a221d7a"
CFG = b"#[cfg(any(not(worker_decisions_hia), test))]\n"
ORIGINAL_DECLARATION = b"fn classify_flush_ack("
RETAINED_DECLARATION = CFG + b"fn classify_flush_ack_original("
BLOCKS = (
    (b"// BEGIN SELECTED ACK FLUSH VERDICT DISPATCH V1\n",
     b"// END SELECTED ACK FLUSH VERDICT DISPATCH V1\n\n", "96a26d565e2894cf21aa3aaa38729ce48407f837914a064adc9562179839a180"),
    (b"// BEGIN SELECTED ACK FLUSH VERDICT TESTS V1\n",
     b"// END SELECTED ACK FLUSH VERDICT TESTS V1\n\n", "ed4d7d026dcc246f79198fcbab0d9fdbd8fa61151c812d4de03d2fd18207d3f9"),
)
FUNCTIONS = {
    ORIGINAL_DECLARATION: "015fbb84c7d235ec2e722149b9b17ab1c830aa5836fe8d318dfb1fc59753d625",
    b"fn normalize_adapter_tx_hash(": "71ddf87dcda4415c840f9b6c821401e09774b5a341628ba6bdd1d076d423e48a",
    b"fn stage_tx_hash_for_ack(": "bcb5628e7eb3f35dde77f9ab9eb16af33fa050c3d64b260c67664af5096a6903",
    b"fn receipt_hash_observed(": "324ca7ec6bd587856b97010eb97ef0ee8db9916ead4629681cd5e3d8b077471a",
    b"pub(crate) fn process_submission_record(": "124c9dde0d773be9c769ff1ea4a045040406f9550aa40c883e604ff5420ad490",
}
VALUE_CORE_SHA256 = "6176b1ff01a4997624a83a7219bcd8f32472e8f57278f071450905b057b14264"


def require(value, message):
    if not value:
        raise ValueError(message)


def original_function(raw, marker):
    require(raw.count(marker) == 1, "Original Ack function is ambiguous")
    start = raw.index(marker)
    end = raw.index(b"\n}", start) + 2
    block = raw[start:end]
    require(sha256(block).hexdigest() == FUNCTIONS[marker], "Original Ack function changed")
    return block


def recover_original_ack(raw):
    if sha256(raw).hexdigest() != ORIGINAL_SHA256:
        for start_marker, end_marker, expected in BLOCKS:
            require(raw.count(start_marker) == raw.count(end_marker) == 1,
                    "Selected Ack block boundary differs")
            start = raw.index(start_marker)
            end = raw.index(end_marker, start) + len(end_marker)
            require(sha256(raw[start:end]).hexdigest() == expected,
                    "Selected Ack block bytes differ")
            raw = raw[:start] + raw[end:]
        require(raw.count(RETAINED_DECLARATION) == 1
                and raw.count(ORIGINAL_DECLARATION) == 0,
                "Retained Ack declaration differs")
        raw = raw.replace(RETAINED_DECLARATION, ORIGINAL_DECLARATION, 1)
    require(sha256(raw).hexdigest() == ORIGINAL_SHA256,
            "Retained original flush module changed")
    for marker in FUNCTIONS:
        original_function(raw, marker)
    return raw


def original_value_core(raw):
    block = original_function(recover_original_ack(raw), ORIGINAL_DECLARATION)
    core = block[block.index(b"    Ok(\n"):-1]
    require(sha256(core).hexdigest() == VALUE_CORE_SHA256,
            "Original Ack value core changed")
    return core


def read_original_ack(path=None):
    path = ROOT / FLUSH if path is None else Path(path)
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Original Ack source is missing or aliased")
    return recover_original_ack(path.read_bytes())


def recover_publication_original(raw):
    """Restore the earlier fixture's exact frozen file, keeping its old pin.

    That fixture predates the existing task-lock/Ack/Log/ingress selections.
    Reuse their already explicit inverse splices only after the entire current
    retained module has passed its independent identity check above.
    """
    if sha256(raw).hexdigest() != PUBLICATION_ORIGINAL_SHA256:
        from hia.tests import check_worker_task_lock_consumer as previous
        raw = previous.restore_ingress_selection(recover_original_ack(raw))
        for candidate, original in (
            (previous.LOG_CANDIDATE_PREFIX, previous.LOG_ORIGINAL_IMPORTS),
            (previous.CANDIDATE_ACK_IMPORT, previous.ORIGINAL_ACK_IMPORT),
            (previous.ACK_SELECTION, b""),
            (previous.CANDIDATE_IMPORTS, previous.ORIGINAL_IMPORTS),
        ):
            require(raw.count(candidate) == 1, "Original publication selection differs")
            raw = raw.replace(candidate, original, 1)
    require(sha256(raw).hexdigest() == PUBLICATION_ORIGINAL_SHA256,
            "Frozen original publication module changed")
    original_function(raw, ORIGINAL_DECLARATION)
    return raw


def read_original_publication(path=None):
    path = ROOT / FLUSH if path is None else Path(path)
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Original publication source is missing or aliased")
    return recover_publication_original(path.read_bytes())


def original_ack_binding(root=ROOT):
    path = Path(root) / FLUSH
    read_original_ack(path)
    return {
        "retained_file_sha256": ORIGINAL_SHA256,
        "active_file_sha256": sha256(path.read_bytes()).hexdigest(),
        "reader_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "declarations": {marker.decode(): value for marker, value in FUNCTIONS.items()},
        "value_core_sha256": VALUE_CORE_SHA256,
    }
