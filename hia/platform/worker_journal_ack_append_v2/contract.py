"""Versioned Ack output and unchanged borrowed input framing."""
from hia.platform.worker_journal_append_v2 import contract as append

REQUEST = b"WJAAPOB2"
MAGIC = int.from_bytes(b"WJAAO02\0", "little")
BORROWED_MAGIC = int.from_bytes(b"WJAFB01\0", "little")
RESULT_BYTES = 160
BORROWED_BYTES = 144
ACK_PUBLIC = ("trnm_worker_journal_append_ack_borrowed_v2", "trnm_worker_journal_append_ack_v2")
PUBLIC = tuple(sorted((*ACK_PUBLIC, *append.PUBLIC)))
require, digest = append.require, append.digest
