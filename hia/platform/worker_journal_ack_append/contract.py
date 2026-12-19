"""Private time-dependent Ack append composition and qualification transport."""
import struct
PUBLIC = ("trnm_worker_journal_append_ack_borrowed_v1", "trnm_worker_journal_append_ack_v1")
RESULT_BYTES = 160
HEADER = struct.Struct("<6Q")
RESPONSE = struct.Struct("<23Q")
MAGIC = int.from_bytes(b"WJAAO01\0", "little")
NORMAL_MAGIC = int.from_bytes(b"WJAAN01\0", "little")
