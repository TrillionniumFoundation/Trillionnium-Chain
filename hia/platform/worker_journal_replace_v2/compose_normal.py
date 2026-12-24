"""Versioned ordinary framing; live UTF-8 handles never cross stdio."""
from pathlib import Path
import hashlib
from .compose_adapter import ROOT, HERE, replace_once


def compose(root=ROOT):
    raw = (Path(root) / "hia/platform/worker_journal_replace/normal_linux_x64.inc").read_bytes()
    # The whole frozen module is admitted by frozen_v1.json before a build.
    source = raw.decode().replace("trnm_worker_journal_replace_v1", "trnm_worker_journal_replace_v2")
    source = source.replace("WJRLPN1", "WJRLPN2").replace("0x00314e504c524a57", "0x00324e504c524a57")
    return replace_once(source, " call trnm_worker_journal_replace_v2\n mov [rsp+40],rax", """ /* Use an explicit outgoing stack argument without shifting live spans. */
 lea rax,[rsp+128]
 mov qword ptr [rax],0
 sub rsp,16
 mov [rsp],rax
 call trnm_worker_journal_replace_v2
 add rsp,16
 mov [rsp+40],rax
 mov rdi,[rsp+128]
 test rdi,rdi
 jz wjr_normal_released
 call trnm_worker_journal_replace_utf8_release_v2
 test rax,rax
 jnz wjr_normal_resource
 mov qword ptr [rsp+128],0
wjr_normal_released:""").encode()


if __name__ == "__main__":
    with (HERE / "normal_linux_x64.inc").open("xb") as stream:
        stream.write(compose())
