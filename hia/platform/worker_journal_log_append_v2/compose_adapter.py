"""Add a same-read diagnostic owner to the unchanged Log transaction order."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREVIOUS = "hia/platform/worker_journal_log_append/adapter_linux_x64.S"
PREVIOUS_SHA256 = "02b471faf67811df29f6562a4de917a19aa671a5c0ed074f0591423ac0e50bb6"


def replace(source, old, new, count):
    if source.count(old) != count:
        raise ValueError("Frozen Log ownership extension is ambiguous: " + old[:60])
    return source.replace(old, new)


def compose(root=ROOT):
    raw = (Path(root) / PREVIOUS).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PREVIOUS_SHA256:
        raise ValueError("Frozen complete Log adapter changed")
    source = raw.decode()
    for old, new in (
        ("trnm_worker_journal_log_append_event_v1", "trnm_worker_journal_log_append_event_v2"),
        ("trnm_worker_journal_log_append_progress_v1", "trnm_worker_journal_log_append_progress_v2"),
        ("trnm_worker_journal_append_log_borrowed_v1", "trnm_worker_journal_append_log_borrowed_v2"),
        ("trnm_worker_journal_append_v1", "trnm_worker_journal_append_v2"),
        ("wjla_", "wjla2_"),
    ):
        source = source.replace(old, new)
    source = replace(source, "0x00313050414c4a57", "0x00323050414c4a57", 1)
    source = replace(source, " mov r9d,1\n jmp wjla2_common", " mov r10,r9\n mov r9d,1\n jmp wjla2_common", 1)
    source = replace(source, " mov r9d,2\n jmp wjla2_common", " mov r10,r9\n mov r9d,2\n jmp wjla2_common", 1)
    source = replace(source, "wjla2_common:\n test r8,r8", "wjla2_common:\n test r10,r10\n jz wjla2_initial_abi\n test r8,r8", 1)
    source = replace(source, " mov [rsp+40],r9\n mov qword ptr [rsp+48],0", """ mov [rsp+40],r9
 mov [rsp+72],r10
 mov qword ptr [r10],0
 mov qword ptr [rsp+48],0""", 1)
    source = replace(source, " add r8,32\n call trnm_worker_journal_append_v2", """ add r8,32
 mov r9,[rsp+72]
 call trnm_worker_journal_append_v2""", 1)
    source = replace(source, "trnm_worker_journal_append_log_borrowed_v2:\n test r8,r8", """trnm_worker_journal_append_log_borrowed_v2:
 test r9,r9
 jz wjla2_initial_abi
 test r8,r8""", 1)
    source = replace(source, " mov [rsp+32],r8\n mov qword ptr [rsp+40],0", """ mov [rsp+32],r8
 mov [rsp+72],r9
 mov qword ptr [r9],0
 mov qword ptr [rsp+40],0""", 1)
    source = replace(source, " mov r9,[rsp+24]\n call wjla2_common", """ mov r9,[rsp+24]
 mov r10,[rsp+72]
 call wjla2_common""", 1)
    return source.encode()


if __name__ == "__main__":
    with (HERE / "adapter_linux_x64.S").open("xb") as stream:
        stream.write(compose())
