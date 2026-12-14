"""Retain authentic failed raw owners around the frozen complete typed reader."""
from pathlib import Path
import hashlib
from .compose_adapter import once

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = "hia/platform/worker_journal_typed_read/adapter_linux_x64.S"
BASE_SHA256 = "ff3787342ad295b462d83612e08eaa9777e35f1c359472a2f8c608b11a9a5fde"


def compose(root=ROOT):
    raw = (Path(root) / BASE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASE_SHA256:
        raise ValueError("Frozen complete typed reader changed")
    source = raw.decode()
    for kind in ("ack", "ingress"):
        before = "trnm_worker_journal_typed_read_" + kind + "_v1:\n mov r8d,"
        source = once(source, before,
            "trnm_worker_journal_typed_read_" + kind + "_v1:\n test r8,r8\n jz wjt_bad_argument\n mov r9,r8\n mov r8d,")
    source = once(source, ".set ERRORMAGIC,0x0031524552544a57",
                  ".set ERRORMAGIC,0x0032524552544a57")
    source = once(source, " mov [rbp-64],r8\n",
        " mov [rbp-64],r8\n mov [rbp-280],r9\n mov qword ptr [r9],0\n mov qword ptr [rbp-288],0\n")
    source = once(source, """wjt_reader_failure:
 mov [rbp-200],rax
 mov rdx,[rbp-56]
 mov qword ptr [rdx+16],1
 jmp wjt_cleanup
""", """wjt_reader_failure:
 mov [rbp-200],rax
 mov rdx,[rbp-56]
 mov qword ptr [rdx+16],1
 movabs rdx,0x600000000
 cmp rax,rdx
 jne wjt_cleanup
 /* The unchanged v3 reader has already released the actual File. */
 cmp qword ptr [rbp-72],0
 je wjt_component_failure
 mov qword ptr [rbp-288],1
 jmp wjt_cleanup
""")
    source = once(source, """ movabs rax,JSONTAG
 or rax,[rbp-264]
 mov [rbp-200],rax
 jmp wjt_cleanup
""", """ movabs rax,JSONTAG
 or rax,[rbp-264]
 mov [rbp-200],rax
 mov qword ptr [rbp-288],2
 jmp wjt_cleanup
""")
    source = once(source, """wjt_cleanup_raw:
 mov rdi,[rbp-72]
 test rdi,rdi
 jz wjt_cleanup_complete
 call wjt_reader_release
""", """wjt_cleanup_raw:
 mov rdi,[rbp-72]
 test rdi,rdi
 jz wjt_cleanup_complete
 cmp qword ptr [rbp-288],0
 jne wjt_cleanup_complete
 call wjt_reader_release
""")
    source = once(source, """wjt_return:
 mov rax,[rbp-200]
""", """wjt_return:
 cmp qword ptr [rbp-288],0
 je wjt_return_status
 mov rdi,[rbp-72]
 mov rsi,[rbp-56]
 mov rdx,[rbp-200]
 mov rcx,[rbp-288]
 call wjlk2_seal_diagnostic
 test rax,rax
 jnz wjt_failed_seal
 mov rdx,[rbp-280]
 mov rax,[rbp-72]
 mov [rdx],rax
 jmp wjt_return_status
wjt_failed_seal:
 /* A seal failure is a distinct native/protocol result. The original error
  * cannot be published without its authentic immutable owner. */
 mov [rbp-200],rax
 mov rdx,[rbp-56]
 mov qword ptr [rdx+16],3
 mov rdi,[rbp-72]
 call wjt_reader_release
 test rax,rax
 jnz wjt_cleanup_abort
wjt_return_status:
 mov rax,[rbp-200]
""")
    source = once(source, '.include "normal_linux_x64.inc"', ACCESSORS)
    # Keep WJTRD01 and WJACKR01: genuine frozen set kernels consume that wire.
    source = source.replace("trnm_worker_journal_typed_read_", "wjlk2_typed_read_")
    source = source.replace("_v1", "_v2")
    source = source.replace("wjt_", "wjlk2_")
    return source.encode()


ACCESSORS = r'''/* Only unused raw header[128..256) becomes the sealed failure context.
 * The original reader header and every raw byte stay unchanged. */
.set WJLK2_RAW_MAGIC,0x3330305741524a57
.set WJLK2_CONTEXT_MAGIC,0x003230444c414a57
.set WJLK2_UTF8TAG,0x600000000
.set WJLK2_RAW_ALLOCATION,67117056

/* rdi=raw, rsi=original320, rdx=status, rcx=kind1/2. */
wjlk2_seal_diagnostic:
 SAVE 8
 mov r12,rdi
 mov r13,rsi
 mov r14,rdx
 mov r15,rcx
 test r12,r12
 jz wjlk2_seal_bad
 movabs rax,WJLK2_RAW_MAGIC
 cmp [r12],rax
 jne wjlk2_seal_bad
 cmp qword ptr [r12+8],WJLK2_RAW_ALLOCATION
 jne wjlk2_seal_bad
 cmp qword ptr [r12+24],67108864
 ja wjlk2_seal_bad
 cmp qword ptr [r12+72],1
 jne wjlk2_seal_bad
 cmp qword ptr [r12+128],0
 jne wjlk2_seal_bad
 movabs rax,ERRORMAGIC
 cmp [r13],rax
 jne wjlk2_seal_bad
 cmp r15,1
 je wjlk2_seal_utf8
 cmp r15,2
 jne wjlk2_seal_bad
 cmp qword ptr [r13+16],2
 jne wjlk2_seal_bad
 cmp qword ptr [r13+24],0
 je wjlk2_seal_bad
 cmp qword ptr [r12+104],0
 jne wjlk2_seal_bad
 mov rax,r14
 shr rax,32
 cmp rax,9
 jne wjlk2_seal_bad
 mov eax,r14d
 test eax,eax
 jz wjlk2_seal_bad
 cmp [r13+104],rax
 jne wjlk2_seal_bad
 mov rbx,[r13+32]
 mov rbp,[r13+40]
 test rbp,rbp
 jz wjlk2_seal_bad
 jmp wjlk2_seal_bounds
wjlk2_seal_utf8:
 cmp qword ptr [r13+16],1
 jne wjlk2_seal_bad
 movabs rax,WJLK2_UTF8TAG
 cmp r14,rax
 jne wjlk2_seal_bad
 cmp [r12+104],rax
 jne wjlk2_seal_bad
 mov rax,[r12+112]
 cmp [r13+48],rax
 jne wjlk2_seal_bad
 mov rax,[r12+120]
 cmp [r13+56],rax
 jne wjlk2_seal_bad
 xor ebx,ebx
 mov rbp,[r12+24]
wjlk2_seal_bounds:
 cmp rbx,[r12+24]
 ja wjlk2_seal_bad
 mov rax,[r12+24]
 sub rax,rbx
 cmp rbp,rax
 ja wjlk2_seal_bad
 mov rdi,r12
 mov esi,4096
 mov edx,3
 mov eax,10
 syscall
 test rax,rax
 js wjlk2_seal_errno
 movabs rax,WJLK2_CONTEXT_MAGIC
 mov [r12+128],rax
 mov [r12+136],r15
 mov rax,[r12+24]
 mov [r12+144],rax
 mov [r12+152],rbx
 mov [r12+160],rbp
 mov rax,[r12+40]
 mov [r12+168],rax
 mov rax,[r12+56]
 mov [r12+176],rax
 mov rax,[r12+8]
 mov [r12+184],rax
 mov [r12+192],r14
 mov rax,[r13+24]
 mov [r12+200],rax
 mov rax,[r13+80]
 mov [r12+208],rax
 mov rax,[r13+88]
 mov [r12+216],rax
 mov rax,[r13+96]
 mov [r12+224],rax
 mov rax,[r13+104]
 mov [r12+232],rax
 mov rax,[r13+48]
 mov [r12+240],rax
 mov rax,[r13+56]
 mov [r12+248],rax
 mov rdi,r12
 mov esi,4096
 mov edx,1
 mov eax,10
 syscall
 test rax,rax
 js wjlk2_seal_errno
 xor eax,eax
 jmp wjlk2_seal_return
wjlk2_seal_bad:
 movabs rax,ABITAG+2
 jmp wjlk2_seal_return
wjlk2_seal_errno:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
wjlk2_seal_return:
 RESTORE 8

.macro WJLK2_CHECK_OWNER
 test rdi,rdi
 jz wjlk2_diagnostic_bad_owner
 movabs rax,WJLK2_RAW_MAGIC
 cmp [rdi],rax
 jne wjlk2_diagnostic_bad_owner
 movabs rax,WJLK2_CONTEXT_MAGIC
 cmp [rdi+128],rax
 jne wjlk2_diagnostic_bad_owner
 cmp qword ptr [rdi+8],WJLK2_RAW_ALLOCATION
 jne wjlk2_diagnostic_bad_owner
 cmp qword ptr [rdi+72],1
 jne wjlk2_diagnostic_bad_owner
 mov rax,[rdi+144]
 cmp [rdi+24],rax
 jne wjlk2_diagnostic_bad_owner
 cmp rax,67108864
 ja wjlk2_diagnostic_bad_owner
 cmp [rdi+152],rax
 ja wjlk2_diagnostic_bad_owner
 sub rax,[rdi+152]
 cmp [rdi+160],rax
 ja wjlk2_diagnostic_bad_owner
.endm

.globl trnm_worker_journal_ack_lookup_diagnostic_view_v2
.type trnm_worker_journal_ack_lookup_diagnostic_view_v2,@function
trnm_worker_journal_ack_lookup_diagnostic_view_v2:
 test rsi,rsi
 jz wjlk2_diagnostic_bad_argument
 test rdx,rdx
 jz wjlk2_diagnostic_bad_argument
 WJLK2_CHECK_OWNER
 mov rax,[rdi+152]
 lea rax,[rdi+rax+4096]
 mov [rsi],rax
 mov rax,[rdi+160]
 mov [rdx],rax
 xor eax,eax
 ret
.size trnm_worker_journal_ack_lookup_diagnostic_view_v2,.-trnm_worker_journal_ack_lookup_diagnostic_view_v2

.globl trnm_worker_journal_ack_lookup_diagnostic_context_v2
.type trnm_worker_journal_ack_lookup_diagnostic_context_v2,@function
trnm_worker_journal_ack_lookup_diagnostic_context_v2:
 test rsi,rsi
 jz wjlk2_diagnostic_bad_argument
 WJLK2_CHECK_OWNER
 mov rax,rsi
 lea rsi,[rdi+128]
 mov rdi,rax
 mov ecx,16
 cld
 rep movsq
 xor eax,eax
 ret
.size trnm_worker_journal_ack_lookup_diagnostic_context_v2,.-trnm_worker_journal_ack_lookup_diagnostic_context_v2

.globl trnm_worker_journal_ack_lookup_diagnostic_release_v2
.type trnm_worker_journal_ack_lookup_diagnostic_release_v2,@function
trnm_worker_journal_ack_lookup_diagnostic_release_v2:
 WJLK2_CHECK_OWNER
 jmp wjt_reader_release
.size trnm_worker_journal_ack_lookup_diagnostic_release_v2,.-trnm_worker_journal_ack_lookup_diagnostic_release_v2

wjlk2_diagnostic_bad_argument:
 movabs rax,ABITAG+1
 ret
wjlk2_diagnostic_bad_owner:
 movabs rax,ABITAG+2
 ret
'''


if __name__ == "__main__":
    (HERE / "typed_adapter_linux_x64.S").write_bytes(compose())
