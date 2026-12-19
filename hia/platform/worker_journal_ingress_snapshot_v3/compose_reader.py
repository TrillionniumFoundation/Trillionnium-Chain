"""Fresh reader ownership: retain the actual mmap only on original UTF-8 failure."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "worker_journal_read/adapter_linux_x64.S"
BASE_SHA256 = "cc23fdd6b71a716f0e34f3fe7738ec262afdc1ca80ae7d295eb24606cf874a14"


def compose():
    raw = BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASE_SHA256:
        raise ValueError("Frozen original reader adapter changed")
    source = raw.decode()

    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError("Missing or ambiguous UTF-8 reader anchor: " + old[:80])
        source = source.replace(old, new)

    replace(".set RESULT_MAGIC,0x31444145524a5754",
            ".set RESULT_MAGIC,0x3330305741524a57")  # WJRAW003
    replace(" movabs rax,0x3130444145524a57\n", " movabs rax,0x3330305053524a57\n")  # WJRSP003
    replace(" call wjr_read_raw\n test rax,rax\n jnz normal_path_done\n mov r13,[rsp+224]\n",
            """ call wjr_read_raw
 test rax,rax
 jz normal_raw_owned
 movabs rdx,UTF8TAG
 cmp rax,rdx
 jne normal_path_done
normal_raw_owned:
 mov r13,[rsp+224]
""")
    replace(" call wjr_read_locked\n test rax,rax\n jnz normal_publish\n mov r13,[rsp+224]\n",
            """ call wjr_read_locked
 test rax,rax
 jz normal_locked_owned
 movabs rdx,UTF8TAG
 cmp rax,rdx
 jne normal_publish
normal_locked_owned:
 mov r13,[rsp+224]
""")
    replace(" call wjr_read_locked\n test rax,rax\n jnz raw_file_cleanup\n mov rdi,[rsp]\n",
            """ call wjr_read_locked
 test rax,rax
 jz raw_after_read
 movabs rdx,UTF8TAG
 cmp rax,rdx
 jne raw_file_cleanup
 /* Original read_locked failure skips the final named-file check. Drop the
  * actual File before publishing this independent failed byte allocation. */
 mov [rsp+16],rax
 mov rdi,[rsp]
 call file_image+FILE_RELEASE
 test rax,rax
 jnz cleanup_fatal
 mov rdx,[rsp+8]
 mov [r12],rdx
 mov rax,[rsp+16]
 jmp raw_return
raw_after_read:
 mov rdi,[rsp]
""")
    replace("""locked_validator_utf8:
 mov rax,[rsp+16]
 mov [r14],rax
 mov rax,[rsp+24]
 mov [r14+8],rax
 movabs rax,UTF8TAG
 jmp locked_cleanup
""", """locked_validator_utf8:
 /* Genuine HIA has classified these exact already-read bytes. Preserve the
  * same mmap, including the original diagnostic, before private state dies.
  * No raw bytes are recopied and no native validation is invoked again. */
 mov rax,[rsp+16]
 mov [r15+112],rax
 mov rax,[rsp+24]
 mov [r15+120],rax
 mov [r15+24],rbx
 mov qword ptr [r15+72],1
 movabs rax,UTF8TAG
 mov [r15+104],rax
 mov rdi,r15
 mov rsi,[r15+8]
 mov edx,1
 mov eax,10
 syscall
 test rax,rax
 js locked_protection
 mov rax,[r15+112]
 mov [r14],rax
 mov rax,[r15+120]
 mov [r14+8],rax
 mov [r13],r15
 movabs rax,UTF8TAG
 jmp locked_return
""")
    source = source.replace("/* read_raw(path,length,out_result,utf8_detail), outputs atomic on refusal.",
                            "/* New private reader: status 0 or UTF8TAG publishes an owned result.")
    return source.encode()


if __name__ == "__main__":
    (HERE / "reader_adapter_linux_x64.S").write_bytes(compose())
