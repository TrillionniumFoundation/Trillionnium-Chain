"""Fresh Log result identity; the shared append diagnostic ABI is unchanged."""
from hia.platform.worker_journal_append_v2 import contract as append

require, digest = append.require, append.digest
MAGIC = int.from_bytes(b"WJLAP02\0", "little")
NORMAL_MAGIC = int.from_bytes(b"WJLPN02\0", "little")
REQUEST = b"WJLAPOB2"
RESULT_BYTES = 96
PUBLIC = (
    "trnm_worker_journal_append_log_borrowed_v2",
    "trnm_worker_journal_log_append_event_v2",
    "trnm_worker_journal_log_append_progress_v2",
)
GLOBALS = (*PUBLIC, "wjla2_encode_hia")
REQUIRED_NATIVE_IMPORTS = ("trnm_worker_journal_append_v2",)
