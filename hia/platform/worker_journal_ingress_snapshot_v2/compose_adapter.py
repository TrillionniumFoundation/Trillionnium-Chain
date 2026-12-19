"""A checked v2 snapshot splice retaining the first failed decoder's live data.

Assembly remains the explicit platform ownership and ABI boundary. Diagnostic
selection and copying execute the separate genuine HIA capture component.
"""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "worker_journal_ingress_snapshot/adapter_linux_x64.S"
BASE_SHA256 = "d568f63fc98a70d053c7a2299e565e8244d3bdfc83aa4e76f85de41868dcd9ea"


def compose():
    raw = BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASE_SHA256:
        raise ValueError("Frozen snapshot adapter changed; v2 composition needs review")
    source = raw.decode()

    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError("Missing or ambiguous v2 snapshot anchor: " + old[:80])
        source = source.replace(old, new)

    replace("trnm_worker_journal_ingress_snapshot_read_v1:\n mov r8d,2\n",
            "trnm_worker_journal_ingress_snapshot_read_v1:\n mov r9,r8\n mov r8d,2\n")
    replace("wjt_read:\n", "wjt_read:\n test r9,r9\n jz wjt_bad_argument\n")
    replace(" sub rsp,2048\n", " sub rsp,2048\n mov [rbp-2000],r9\n mov qword ptr [rbp-2008],0\n mov qword ptr [rbp-2016],0\n")
    replace(".set ERRORMAGIC,0x0031524552544a57", ".set ERRORMAGIC,0x0032524553494a57")
    # A fresh private tail marker prevents accidental cross-version digest use.
    if source.count("0x0031304e53494a57") != 2:
        raise ValueError("Snapshot private tail marker occurrences changed")
    source = source.replace("0x0031304e53494a57", "0x0032304e53494a57")
    replace(" movabs rax,JSONTAG\n or rax,[rbp-264]\n mov [rbp-200],rax\n jmp wjt_cleanup\n", """ /* The first failed decoder and its scratch are still live here. */
 mov rax,[rbp-248]
 add rax,352
 jc wjt_component_failure
 add rax,4095
 jc wjt_component_failure
 and rax,-4096
 mov [rbp-2016],rax
 mov rdi,rax
 call wjt_allocate
 cmp rax,-4095
 jae wjt_allocation_failure
 mov [rbp-2008],rax
 mov rdi,[rbp-128]
 mov rsi,[rbp-208]
 lea rdx,[rax+64]
 mov rcx,[rbp-2016]
 sub rcx,64
 mov r8,[rbp-112]
 mov r9,[rbp-208]
 call wjt_capture
 test rax,rax
 jnz wjt_component_failure
 mov rbx,[rbp-2008]
 movabs rax,0x32304f4544494a57
 mov [rbx],rax
 mov rax,[rbp-2016]
 mov [rbx+8],rax
 mov rax,[rbx+72]
 mov [rbx+16],rax
 mov qword ptr [rbx+24],0
 mov rax,[rbp-256]
 mov [rbx+32],rax
 mov rax,[rbp-240]
 mov [rbx+40],rax
 mov rax,[rbp-248]
 mov [rbx+48],rax
 mov rax,[rbp-88]
 mov [rbx+56],rax
 mov rdi,rbx
 mov rsi,[rbp-2016]
 mov edx,1
 mov eax,10
 syscall
 cmp rax,-4095
 jae wjt_allocation_failure
 movabs rax,JSONTAG
 or rax,[rbp-264]
 mov [rbp-200],rax
 jmp wjt_cleanup
""")
    replace("wjt_return:\n mov rax,[rbp-200]\n", """wjt_return:
 mov rdi,[rbp-2008]
 test rdi,rdi
 jz wjt_return_result
 mov rax,[rbp-200]
 shr rax,32
 cmp eax,9
 jne wjt_discard_diagnostic
 mov rdx,[rbp-2000]
 mov [rdx],rdi
 jmp wjt_return_result
wjt_discard_diagnostic:
 mov rsi,[rbp-2016]
 mov eax,11
 syscall
 test rax,rax
 jnz wjt_cleanup_abort
wjt_return_result:
 mov rax,[rbp-200]
""")
    replace('.section .wjt_read_rx,"ax",@progbits\n', """/* These APIs accept only a live diagnostic produced by this image. */
.globl trnm_worker_journal_ingress_snapshot_diagnostic_view_v1
.type trnm_worker_journal_ingress_snapshot_diagnostic_view_v1,@function
trnm_worker_journal_ingress_snapshot_diagnostic_view_v1:
 test rsi,rsi
 jz wjt_bad_argument
 test rdx,rdx
 jz wjt_bad_argument
 test rdi,rdi
 jz wjt_bad_owner
 movabs rax,0x32304f4544494a57
 cmp [rdi],rax
 jne wjt_bad_owner
 lea rax,[rdi+64]
 mov [rsi],rax
 mov rax,[rdi+16]
 mov [rdx],rax
 xor eax,eax
 ret
.size trnm_worker_journal_ingress_snapshot_diagnostic_view_v1,.-trnm_worker_journal_ingress_snapshot_diagnostic_view_v1

.globl trnm_worker_journal_ingress_snapshot_diagnostic_context_v1
.type trnm_worker_journal_ingress_snapshot_diagnostic_context_v1,@function
trnm_worker_journal_ingress_snapshot_diagnostic_context_v1:
 test rsi,rsi
 jz wjt_bad_argument
 test rdi,rdi
 jz wjt_bad_owner
 movabs rax,0x32304f4544494a57
 cmp [rdi],rax
 jne wjt_bad_owner
 mov rax,[rdi+32]
 mov [rsi],rax
 mov rax,[rdi+40]
 mov [rsi+8],rax
 mov rax,[rdi+48]
 mov [rsi+16],rax
 mov rax,[rdi+56]
 mov [rsi+24],rax
 xor eax,eax
 ret
.size trnm_worker_journal_ingress_snapshot_diagnostic_context_v1,.-trnm_worker_journal_ingress_snapshot_diagnostic_context_v1

.globl trnm_worker_journal_ingress_snapshot_diagnostic_release_v1
.type trnm_worker_journal_ingress_snapshot_diagnostic_release_v1,@function
trnm_worker_journal_ingress_snapshot_diagnostic_release_v1:
 test rdi,rdi
 jz wjt_bad_owner
 movabs rax,0x32304f4544494a57
 cmp [rdi],rax
 jne wjt_bad_owner
 mov rsi,[rdi+8]
 mov eax,11
 syscall
 cmp rax,-4095
 jae wjt_release_error
 xor eax,eax
 ret
.size trnm_worker_journal_ingress_snapshot_diagnostic_release_v1,.-trnm_worker_journal_ingress_snapshot_diagnostic_release_v1

.section .wjt_read_rx,"ax",@progbits
""")
    # Every newly public entry uses the new namespace. No v1 product is edited.
    source = source.replace("_v1", "_v2")
    return source.encode()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    arguments = parser.parse_args()
    path = HERE / "adapter_linux_x64.S"
    expected = compose()
    if arguments.check:
        if path.read_bytes() != expected:
            raise ValueError("V2 snapshot adapter differs from the checked splice")
    else:
        path.write_bytes(expected)
