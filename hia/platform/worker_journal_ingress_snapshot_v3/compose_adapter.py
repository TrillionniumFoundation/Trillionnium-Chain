"""Version 3 snapshot composition with an independent original UTF-8 owner."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "worker_journal_ingress_snapshot_v2/adapter_linux_x64.S"
BASE_SHA256 = "4768fbb8d3ecabeb2e952068c753aa3bc938dbc0e316f0a6b1178ec4a3dfb27d"


def compose():
    raw = BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASE_SHA256:
        raise ValueError("Frozen v2 snapshot adapter changed")
    source = raw.decode()

    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError("Missing or ambiguous v3 snapshot anchor: " + old[:80])
        source = source.replace(old, new)

    replace("trnm_worker_journal_ingress_snapshot_read_v2:\n mov r9,r8\n",
            """trnm_worker_journal_ingress_snapshot_read_v2:
 test r9,r9
 jz wjt_bad_argument
 mov r10,r9
 mov r9,r8
""")
    replace(" mov qword ptr [rbp-2016],0\n", """ mov qword ptr [rbp-2016],0
 mov [rbp-2024],r10
 mov qword ptr [rbp-2032],0
""")
    replace(".set ERRORMAGIC,0x0032524553494a57", ".set ERRORMAGIC,0x0033524553494a57")
    if source.count("0x0032304e53494a57") != 2 or source.count("0x32304f4544494a57") != 4:
        raise ValueError("Frozen v2 private owner marker roster changed")
    source = source.replace("0x0032304e53494a57", "0x0033304e53494a57")
    source = source.replace("0x32304f4544494a57", "0x33304f4544494a57")
    replace("""wjt_reader_failure:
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
 /* The new reader has already dropped its actual File. Move only its
  * same-invocation failed raw allocation out of ordinary private cleanup. */
 mov rax,[rbp-72]
 test rax,rax
 jz wjt_component_failure
 mov [rbp-2032],rax
 mov qword ptr [rbp-72],0
 jmp wjt_cleanup
""")
    replace("wjt_return:\n mov rdi,[rbp-2008]\n", """wjt_return:
 mov rdi,[rbp-2032]
 test rdi,rdi
 jz wjt_return_json_diagnostic
 movabs rax,0x600000000
 cmp [rbp-200],rax
 jne wjt_discard_utf8
 mov rdx,[rbp-2024]
 mov [rdx],rdi
 jmp wjt_return_json_diagnostic
wjt_discard_utf8:
 call wjt_reader_release
 test rax,rax
 jnz wjt_cleanup_abort
wjt_return_json_diagnostic:
 mov rdi,[rbp-2008]
""")
    replace('.section .wjt_read_rx,"ax",@progbits\n', """/* Original UTF-8 bytes remain in their actual failed reader allocation. */
.macro CHECK_UTF8_OWNER
 test rdi,rdi
 jz wjt_bad_owner
 movabs rax,0x3330305741524a57
 cmp [rdi],rax
 jne wjt_bad_owner
 movabs rax,0x600000000
 cmp [rdi+104],rax
 jne wjt_bad_owner
.endm

.globl trnm_worker_journal_ingress_snapshot_utf8_view_v2
.type trnm_worker_journal_ingress_snapshot_utf8_view_v2,@function
trnm_worker_journal_ingress_snapshot_utf8_view_v2:
 test rsi,rsi
 jz wjt_bad_argument
 test rdx,rdx
 jz wjt_bad_argument
 CHECK_UTF8_OWNER
 lea rax,[rdi+4096]
 mov [rsi],rax
 mov rax,[rdi+24]
 mov [rdx],rax
 xor eax,eax
 ret
.size trnm_worker_journal_ingress_snapshot_utf8_view_v2,.-trnm_worker_journal_ingress_snapshot_utf8_view_v2

.globl trnm_worker_journal_ingress_snapshot_utf8_context_v2
.type trnm_worker_journal_ingress_snapshot_utf8_context_v2,@function
trnm_worker_journal_ingress_snapshot_utf8_context_v2:
 test rsi,rsi
 jz wjt_bad_argument
 CHECK_UTF8_OWNER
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
.size trnm_worker_journal_ingress_snapshot_utf8_context_v2,.-trnm_worker_journal_ingress_snapshot_utf8_context_v2

.globl trnm_worker_journal_ingress_snapshot_utf8_release_v2
.type trnm_worker_journal_ingress_snapshot_utf8_release_v2,@function
trnm_worker_journal_ingress_snapshot_utf8_release_v2:
 CHECK_UTF8_OWNER
 jmp wjt_reader_release
.size trnm_worker_journal_ingress_snapshot_utf8_release_v2,.-trnm_worker_journal_ingress_snapshot_utf8_release_v2

.section .wjt_read_rx,"ax",@progbits
""")
    source = source.replace("_v2", "_v3")
    source = source.replace("The unchanged reader completes admission", "The new same-byte reader completes admission")
    return source.encode()


if __name__ == "__main__":
    (HERE / "adapter_linux_x64.S").write_bytes(compose())
