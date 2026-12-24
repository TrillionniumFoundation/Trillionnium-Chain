"""Preserve the frozen clock/serialization transaction and forward its owner."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREVIOUS = "hia/platform/worker_journal_ack_append/adapter_linux_x64.S"
PREVIOUS_SHA256 = "85fc3872bd75a1b0354f29c46e6c715b5b629f098f702b7dc1caedc0db3363c1"


def replace(source, old, new, count):
    if source.count(old) != count:
        raise ValueError("Frozen Ack ownership extension is ambiguous: " + old[:50])
    return source.replace(old, new)


def compose(root=ROOT):
    raw = (Path(root) / PREVIOUS).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PREVIOUS_SHA256:
        raise ValueError("Frozen complete Ack adapter changed")
    source = raw.decode()
    source = source.replace("trnm_worker_journal_append_ack_borrowed_v1", "trnm_worker_journal_append_ack_borrowed_v2")
    source = source.replace("trnm_worker_journal_append_ack_v1", "trnm_worker_journal_append_ack_v2")
    source = source.replace("trnm_worker_journal_append_v1", "trnm_worker_journal_append_v2")
    source = source.replace("trnm_worker_now_ms_v1", "wjaa2_now_ms")
    source = source.replace("wjaa_encode_hia", "wjaa2_encode_hia")
    source = replace(source, "0x0031304f41414a57", "0x0032304f41414a57", 1)
    source = replace(source, " test r8,r8\n jz wjaa_initial_abi", """ test r9,r9
 jz wjaa_initial_abi
 test r8,r8
 jz wjaa_initial_abi""", 2)
    source = replace(source, " mov [rsp+32],r8\n mov qword ptr [rsp+48],0", """ mov [rsp+32],r8
 mov [rsp+80],r9
 mov qword ptr [r9],0
 mov qword ptr [rsp+48],0""", 2)
    source = replace(source, " add r8,96\n call trnm_worker_journal_append_v2", """ add r8,96
 mov r9,[rsp+80]
 call trnm_worker_journal_append_v2""", 1)
    return source.encode()


if __name__ == "__main__":
    with (HERE / "adapter_linux_x64.S").open("xb") as stream:
        stream.write(compose())
