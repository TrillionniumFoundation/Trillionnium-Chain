"""Minimal ownership ABI extension of the unchanged complete accepted-set owner."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = "hia/platform/worker_journal_ack_lookup/adapter_linux_x64.S"
BASE_SHA256 = "123d17e83f9c2f45eccf75c6f7fcf4dd93455ec2543e78b1bf1464c2919e8540"


def once(source, before, after):
    if source.count(before) != 1:
        raise ValueError("Frozen Ack lookup anchor changed: " + before[:70])
    return source.replace(before, after, 1)


def compose(root=ROOT):
    raw = (Path(root) / BASE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASE_SHA256:
        raise ValueError("Frozen complete Ack lookup source changed")
    source = raw.decode()
    source = once(source, ".set OWNERMAGIC,0x00314b4c414a5754",
                  ".set OWNERMAGIC,0x00324b4c414a5754")
    source = once(source, "trnm_worker_journal_ack_lookup_load_v1:\n test rdx,rdx",
                  "trnm_worker_journal_ack_lookup_load_v1:\n test r8,r8\n jz wjal_bad_argument\n test rdx,rdx")
    source = once(source, " mov [rbp-24],rcx\n mov qword ptr [rbp-32],0",
                  " mov [rbp-24],rcx\n mov qword ptr [r8],0\n mov qword ptr [rbp-32],0")
    source = once(source, "trnm_worker_journal_ack_lookup_is_task_acked_v1:\n test rcx,rcx",
                  "trnm_worker_journal_ack_lookup_is_task_acked_v1:\n test r9,r9\n jz wjal_bad_argument\n test rcx,rcx")
    source = once(source, " mov rcx,r8\n call trnm_worker_journal_ack_lookup_load_v1",
                  " mov rcx,r8\n mov r8,r9\n call trnm_worker_journal_ack_lookup_load_v1")
    source = source.replace("trnm_worker_journal_typed_read_", "wjlk2_typed_read_")
    source = source.replace("_v1", "_v2")
    source = source.replace("wjal_", "wjals2_")
    return source.encode()


if __name__ == "__main__":
    (HERE / "adapter_linux_x64.S").write_bytes(compose())
