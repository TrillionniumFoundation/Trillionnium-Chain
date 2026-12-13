"""Private complete WorkerEvent/ProgressRecord append composition contract."""
import struct

MAGIC = int.from_bytes(b"WJLAP01\0", "little")
NORMAL_MAGIC = int.from_bytes(b"WJLPN01\0", "little")
RESULT_BYTES = 96
HEADER = struct.Struct("<4Q")
RESPONSE = struct.Struct("<14Q")
ENCODER_REJECT = (10 << 32) | 102
PUBLIC = ("trnm_worker_journal_append_log_borrowed_v1",
          "trnm_worker_journal_log_append_event_v1",
          "trnm_worker_journal_log_append_progress_v1")
