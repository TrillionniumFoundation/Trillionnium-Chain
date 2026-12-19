"""Checked ownership-only splice of the frozen whole replacement owner."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREVIOUS = "hia/platform/worker_journal_replace/adapter_linux_x64.S"
PREVIOUS_SHA256 = "9dc1e64ac78b310ff069c6a2d79f4d23ebc80517526ff882ee16d6c5e129e028"


def replace_once(source, before, after):
    if source.count(before) != 1:
        raise ValueError("Frozen replacement ownership splice is ambiguous")
    return source.replace(before, after, 1)


def compose(root=ROOT):
    raw = (Path(root) / PREVIOUS).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PREVIOUS_SHA256:
        raise ValueError("Frozen whole replacement assembly changed")
    source = raw.decode().replace("trnm_worker_journal_replace_v1", "trnm_worker_journal_replace_v2")
    source = source.replace("0x00314c50524a5754", "0x00324c50524a5754")
    source = replace_once(source, "trnm_worker_journal_replace_v2:\n test r8,r8", """trnm_worker_journal_replace_v2:
 /* Seventh argument owns the unique failure token. Initialize before all
  * valid-call effects. Invalid ABI calls do not promise output writes. */
 mov r10,[rsp+8]
 test r10,r10
 jz wjr_bad_abi
 test r8,r8""")
    source = replace_once(source, " WJR_SAVE 1544\n mov [rsp],rdi", """ WJR_SAVE 1544
 mov r10,[rsp+1600]
 mov [rsp+120],r10
 mov qword ptr [r10],0
 mov [rsp],rdi""")
    source = replace_once(source, " mov rdi,[rsp+40]\n mov rdx,[rsp+104]\n mov [rdi+24],rdx", """ mov rdi,[rsp+40]
 mov rdx,[rsp+56]
 mov rdx,[rdx+24]
 mov [rdi+16],rdx
 mov rdx,[rsp+104]
 mov [rdi+24],rdx""")
    source = replace_once(source, " jz wjr_drop_lock\n call wjr_read_release", """ jz wjr_drop_lock
 /* The v3 raw reader already closed its File. Transfer its immutable
  * same-read allocation only for the exact UTF-8 status. */
 movabs rdx,0x600000000
 cmp qword ptr [rsp+96],rdx
 je wjr_drop_lock
 call wjr_read_release""")
    source = replace_once(source, "wjr_return:\n mov rax,[rsp+96]\n WJR_RESTORE 1544", """wjr_return:
 mov rax,[rsp+96]
 movabs rdx,0x600000000
 cmp rax,rdx
 jne wjr_return_status
 mov rdx,[rsp+120]
 mov rcx,[rsp+56]
 mov [rdx],rcx
wjr_return_status:
 WJR_RESTORE 1544""")
    return replace_once(source, '.include "normal_linux_x64.inc"', ACCESSORS + '\n.include "normal_linux_x64.inc"').encode()


ACCESSORS = r'''/* Live immutable failed reader token; no failed-path reopening. */
.macro WJR_UTF8_OWNER
 test rdi,rdi
 jz wjr_utf8_bad_owner
 movabs rax,0x3330305741524a57
 cmp [rdi],rax
 jne wjr_utf8_bad_owner
 movabs rax,0x600000000
 cmp [rdi+104],rax
 jne wjr_utf8_bad_owner
.endm
.globl trnm_worker_journal_replace_utf8_view_v2
.type trnm_worker_journal_replace_utf8_view_v2,@function
trnm_worker_journal_replace_utf8_view_v2:
 test rsi,rsi
 jz wjr_utf8_bad_argument
 test rdx,rdx
 jz wjr_utf8_bad_argument
 WJR_UTF8_OWNER
 lea rax,[rdi+4096]
 mov [rsi],rax
 mov rax,[rdi+24]
 mov [rdx],rax
 xor eax,eax
 ret
.size trnm_worker_journal_replace_utf8_view_v2,.-trnm_worker_journal_replace_utf8_view_v2
.globl trnm_worker_journal_replace_utf8_context_v2
.type trnm_worker_journal_replace_utf8_context_v2,@function
trnm_worker_journal_replace_utf8_context_v2:
 test rsi,rsi
 jz wjr_utf8_bad_argument
 WJR_UTF8_OWNER
 mov rax,[rdi+24]
 mov [rsi],rax
 mov rax,[rdi+112]
 mov [rsi+8],rax
 mov rax,[rdi+120]
 mov [rsi+16],rax
 mov rax,[rdi+40]
 mov [rsi+24],rax
 mov rax,[rdi+56]
 mov [rsi+32],rax
 mov rax,[rdi+8]
 mov [rsi+40],rax
 xor eax,eax
 ret
.size trnm_worker_journal_replace_utf8_context_v2,.-trnm_worker_journal_replace_utf8_context_v2
.globl trnm_worker_journal_replace_utf8_release_v2
.type trnm_worker_journal_replace_utf8_release_v2,@function
trnm_worker_journal_replace_utf8_release_v2:
 WJR_UTF8_OWNER
 jmp wjr_read_release
.size trnm_worker_journal_replace_utf8_release_v2,.-trnm_worker_journal_replace_utf8_release_v2
wjr_utf8_bad_argument:
 movabs rax,WJR_ABI+1
 ret
wjr_utf8_bad_owner:
 movabs rax,WJR_ABI+2
 ret
'''


if __name__ == "__main__":
    target = HERE / "adapter_linux_x64.S"
    with target.open("xb") as stream:
        stream.write(compose())
