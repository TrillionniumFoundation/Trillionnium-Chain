"""Checked ownership-only extension of the frozen complete append transaction."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREVIOUS = "hia/platform/worker_journal_append/adapter_linux_x64.S"
PREVIOUS_SHA256 = "7d7edf8e9a1373e7e4b44dac0f6646d9bb68ebbe608c0e73fcf9e1488a8d92da"


def once(source, before, after):
    if source.count(before) != 1:
        raise ValueError("Frozen append ownership extension is ambiguous: " + before[:60])
    return source.replace(before, after, 1)


def compose(root=ROOT):
    raw = (Path(root) / PREVIOUS).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PREVIOUS_SHA256:
        raise ValueError("Frozen complete append assembly changed")
    source = raw.decode().replace("trnm_worker_journal_append_v1", "trnm_worker_journal_append_v2")
    source = source.replace("0x0031305050414a57", "0x0032305050414a57")
    source = once(source, "trnm_worker_journal_append_v2:\n test r8,r8", """trnm_worker_journal_append_v2:
 test r9,r9
 jz wja_abi_error
 test r8,r8""")
    source = once(source, " SAVE 2408\n mov [rsp],rdi", """ SAVE 2408
 mov [rsp+120],r9
 mov qword ptr [r9],0
 mov qword ptr [rsp+2288],0
 mov [rsp],rdi""")
    source = once(source, " mov [rdi+56],rdx\n jmp wja_cleanup", """ mov [rdi+56],rdx
 mov qword ptr [rsp+2288],1
 mov qword ptr [rsp+2272],0
 mov rdx,[rsp+48]
 mov rdx,[rdx+24]
 mov [rsp+2280],rdx
 jmp wja_cleanup""")
    source = once(source, "wja_history_ready:\n sub rsi,r14\n lea rdi,[r12+r14]", """wja_history_ready:
 sub rsi,r14
 mov [rsp+2272],r14
 mov [rsp+2280],rsi
 lea rdi,[r12+r14]""")
    source = once(source, " mov edx,2\n jmp wja_json_error", """ mov qword ptr [rsp+2288],2
 mov edx,2
 jmp wja_json_error""")
    source = once(source, " jz wja_cleanup_file\n call wja_reader_release", """ jz wja_cleanup_file
 /* Keep only an authentic failed read/line until the original File and
  * parent allocations have completed their existing cleanup sequence. */
 cmp qword ptr [rsp+2288],0
 jne wja_cleanup_file
 call wja_reader_release""")
    source = once(source, "wja_return:\n mov rax,[rsp+128]\n RESTORE 2408", """wja_return:
 cmp qword ptr [rsp+2288],0
 je wja_return_status
 mov rdi,[rsp+48]
 mov rsi,[rsp+2288]
 mov rdx,[rsp+2272]
 mov rcx,[rsp+2280]
 mov r8,[rsp+128]
 mov r9,[rsp+32]
 call wja2_seal_diagnostic
 test rax,rax
 jnz wja2_drop_failed_seal
 mov rdx,[rsp+120]
 mov rcx,[rsp+48]
 mov [rdx],rcx
 jmp wja_return_status
wja2_drop_failed_seal:
 /* This new owner-construction failure is explicit. It is never normalized
  * into a synthetic UTF-8/Serde error or a successful transaction. */
 mov [rsp+128],rax
 mov rdi,[rsp+48]
 test rdi,rdi
 jz wja_return_status
 call wja_reader_release
wja_return_status:
 mov rax,[rsp+128]
 RESTORE 2408""")
    source = once(source, '.include "normal_linux_x64.inc"', ACCESSORS)
    # A fresh private image/cache namespace permits coexistence with every
    # retained v1 owner. No genuine reader or File instruction is modified.
    source = source.replace("wja_reader_image", "wja2_reader_image")
    source = source.replace("wja_reader_state", "wja2_reader_state")
    source = source.replace(".wja_read_rx", ".wja2_read_rx").replace(".wja_read_rw", ".wja2_read_rw")
    source = source.replace(" call f0\n", " call wja2_policy_hia\n")
    return source.encode()


ACCESSORS = r'''/* The v3 raw result owns one mmap. Its first 128 bytes and all raw data
 * remain unchanged. Only the unused second 128 bytes are initialized here,
 * before publication, and the complete header is returned to read-only.
 * Thus checked release remains one unchanged munmap, including retry. */
.set WJA2_RAW_MAGIC,0x3330305741524a57
.set WJA2_CONTEXT_MAGIC,0x0032305844414a57
.set WJA2_UTF8TAG,0x600000000
.set WJA2_RAW_ALLOCATION,67117056
wja2_seal_diagnostic:
 SAVE 8
 mov r12,rdi
 mov r13,rsi
 mov r14,rdx
 mov r15,rcx
 mov rbx,r8
 mov rbp,r9
 test r12,r12
 jz wja2_seal_bad
 movabs rax,WJA2_RAW_MAGIC
 cmp [r12],rax
 jne wja2_seal_bad
 cmp qword ptr [r12+8],WJA2_RAW_ALLOCATION
 jne wja2_seal_bad
 cmp qword ptr [r12+24],67108864
 ja wja2_seal_bad
 cmp qword ptr [r12+72],1
 jne wja2_seal_bad
 cmp qword ptr [r12+128],0
 jne wja2_seal_bad
 cmp r14,[r12+24]
 ja wja2_seal_bad
 mov rax,[r12+24]
 sub rax,r14
 cmp r15,rax
 ja wja2_seal_bad
 movabs rax,APPEND_MAGIC
 cmp [rbp],rax
 jne wja2_seal_bad
 cmp r13,1
 je wja2_seal_utf8
 cmp r13,2
 jne wja2_seal_bad
 cmp qword ptr [r12+104],0
 jne wja2_seal_bad
 mov rax,rbx
 shr rax,32
 cmp rax,9
 jne wja2_seal_bad
 mov eax,ebx
 cmp rax,1
 jb wja2_seal_bad
 cmp rax,23
 ja wja2_seal_bad
 cmp [rbp+32],rax
 jne wja2_seal_bad
 cmp qword ptr [rbp+40],2
 jne wja2_seal_bad
 jmp wja2_seal_header
wja2_seal_utf8:
 movabs rax,WJA2_UTF8TAG
 cmp rbx,rax
 jne wja2_seal_bad
 cmp [r12+104],rax
 jne wja2_seal_bad
 test r14,r14
 jnz wja2_seal_bad
 cmp r15,[r12+24]
 jne wja2_seal_bad
 mov rax,[r12+112]
 cmp [rbp+48],rax
 jne wja2_seal_bad
 mov rax,[r12+120]
 cmp [rbp+56],rax
 jne wja2_seal_bad
wja2_seal_header:
 mov rdi,r12
 mov esi,4096
 mov edx,3
 mov eax,10
 syscall
 test rax,rax
 js wja2_seal_errno
 movabs rax,WJA2_CONTEXT_MAGIC
 mov [r12+128],rax
 mov [r12+136],r13
 mov rax,[r12+24]
 mov [r12+144],rax
 mov [r12+152],r14
 mov [r12+160],r15
 mov rax,[r12+40]
 mov [r12+168],rax
 mov rax,[r12+56]
 mov [r12+176],rax
 mov rax,[r12+8]
 mov [r12+184],rax
 mov [r12+192],rbx
 lea rsi,[rbp+8]
 lea rdi,[r12+200]
 mov ecx,7
 cld
 rep movsq
 mov rdi,r12
 mov esi,4096
 mov edx,1
 mov eax,10
 syscall
 test rax,rax
 js wja2_seal_errno
 xor eax,eax
 jmp wja2_seal_return
wja2_seal_bad:
 movabs rax,ABITAG+2
 jmp wja2_seal_return
wja2_seal_errno:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
wja2_seal_return:
 RESTORE 8

/* These accessors accept only their caller's live exclusive token. They do
 * not authenticate arbitrary addresses and do not permit token copying. */
.macro WJA2_CHECK_OWNER
 test rdi,rdi
 jz wja2_bad_owner
 movabs rax,WJA2_RAW_MAGIC
 cmp [rdi],rax
 jne wja2_bad_owner
 movabs rax,WJA2_CONTEXT_MAGIC
 cmp [rdi+128],rax
 jne wja2_bad_owner
 cmp qword ptr [rdi+8],WJA2_RAW_ALLOCATION
 jne wja2_bad_owner
 mov rax,[rdi+144]
 cmp [rdi+24],rax
 jne wja2_bad_owner
 cmp rax,67108864
 ja wja2_bad_owner
 cmp [rdi+152],rax
 ja wja2_bad_owner
 sub rax,[rdi+152]
 cmp [rdi+160],rax
 ja wja2_bad_owner
.endm

.globl trnm_worker_journal_append_diagnostic_view_v2
.type trnm_worker_journal_append_diagnostic_view_v2,@function
trnm_worker_journal_append_diagnostic_view_v2:
 test rsi,rsi
 jz wja2_bad_argument
 test rdx,rdx
 jz wja2_bad_argument
 WJA2_CHECK_OWNER
 mov rax,[rdi+152]
 lea rax,[rdi+rax+4096]
 mov [rsi],rax
 mov rax,[rdi+160]
 mov [rdx],rax
 xor eax,eax
 ret
.size trnm_worker_journal_append_diagnostic_view_v2,.-trnm_worker_journal_append_diagnostic_view_v2

.globl trnm_worker_journal_append_diagnostic_context_v2
.type trnm_worker_journal_append_diagnostic_context_v2,@function
trnm_worker_journal_append_diagnostic_context_v2:
 test rsi,rsi
 jz wja2_bad_argument
 WJA2_CHECK_OWNER
 mov rax,rsi
 lea rsi,[rdi+128]
 mov rdi,rax
 mov ecx,16
 cld
 rep movsq
 xor eax,eax
 ret
.size trnm_worker_journal_append_diagnostic_context_v2,.-trnm_worker_journal_append_diagnostic_context_v2

.globl trnm_worker_journal_append_diagnostic_release_v2
.type trnm_worker_journal_append_diagnostic_release_v2,@function
trnm_worker_journal_append_diagnostic_release_v2:
 WJA2_CHECK_OWNER
 jmp wja_reader_release
.size trnm_worker_journal_append_diagnostic_release_v2,.-trnm_worker_journal_append_diagnostic_release_v2
wja2_bad_argument:
 movabs rax,ABITAG+1
 ret
wja2_bad_owner:
 movabs rax,ABITAG+2
 ret
'''


if __name__ == "__main__":
    with (HERE / "adapter_linux_x64.S").open("xb") as stream:
        stream.write(compose())
