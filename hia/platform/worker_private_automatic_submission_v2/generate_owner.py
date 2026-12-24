"""Generate the v2 automatic OS owner without changing its frozen v1 inputs.

The object constructor contains reviewed platform ISA. Admission, JSON replay,
commitment, record construction and clock conversion remain genuine HIA.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util

HERE = Path(__file__).resolve().parent
V1 = HERE.parent / "worker_private_automatic_submission"
REQUEST = b"WPAUTOB2"
ADAPTER_BLOB = "d7346941078a5311205e5d39e71a719882ed3e05"
GENERATOR_BLOB = "1ebc6ac029f633ba910970372d53e42ca680c590"


def pinned(path, expected):
    data = path.read_bytes()
    actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if actual != expected:
        raise ValueError(f"Frozen v1 source changed: {path}: {actual}")
    return data.decode()


def replace_once(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f"v2 owner derivation is not unique: {before!r}")
    return source.replace(before, after, 1)


def adapter():
    source = pinned(V1 / "adapter_linux_x64.S", ADAPTER_BLOB)
    source = source.replace("trnm_worker_private_automatic_submission_v1",
                            "trnm_worker_private_automatic_submission_v2")
    source = source.replace("wpa_replay_hia", "wpav2_replay_hia")
    source = source.replace("0x3130304450524157", "0x3230304450524157")
    source = replace_once(source, "movabs rax,0x31304f5455415057",
                          "movabs rax,0x32304f5455415057")
    source = replace_once(source, "mov qword ptr [rbx+8],1",
                          "mov qword ptr [rbx+8],2")
    source = replace_once(source, " mov qword ptr [rsp+816],0\n",
                          " mov qword ptr [rsp+816],0\n"
                          " mov qword ptr [rsp+904],0\n"
                          " mov qword ptr [rsp+912],0\n")
    source = replace_once(source,
        " lea rdx,[rsp+576]\n mov ecx,80\n lea r8,[rsp+960]\n mov r9d,1229\n call wpav2_replay_hia\n test rax,rax\n jnz wpa_replay_error\n movabs rax,0x3230304450524157\n cmp [rsp+576],rax\n jne wpa_invariant\n cmp qword ptr [rsp+584],0\n jne wpa_invariant",
        " lea rdx,[rsp+576]\n mov ecx,320\n lea r8,[rsp+960]\n mov r9d,1229\n call wpav2_replay_hia\n test rax,rax\n jnz wpa_replay_error\n movabs rax,0x3230304450524157\n cmp [rsp+576],rax\n jne wpa_invariant\n cmp qword ptr [rsp+584],0\n jne wpa_invariant")
    source = replace_once(source,
        """wpa_replay:
 mov qword ptr [rbx+16],11
 mov rdi,[rsp+128]
 mov rax,[rsp+144]
 mov [rdi+40],rax
 mov rsi,[rsp+32]
 add rsi,rax
 lea rdx,[rsp+576]
 mov ecx,80
 lea r8,[rsp+960]
 mov r9d,1229
 call wpav2_replay_hia
 test rax,rax
 jnz wpa_replay_error
""",
        """wpa_replay:
 mov qword ptr [rbx+16],11
 /* One owned result captures the first failing decode in this invocation.
  * Its lifetime is independent of the history mapping and filesystem path. */
 mov rsi,[rsp+144]
 add rsi,320
 jc wpa_allocate_overflow
 mov [rsp+912],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rsp+904],rax
 mov rdi,[rsp+128]
 mov rax,[rsp+144]
 mov [rdi+40],rax
 mov rsi,[rsp+32]
 add rsi,rax
 mov rdx,[rsp+904]
 mov rcx,[rsp+912]
 lea r8,[rsp+960]
 mov r9d,1229
 call wpav2_replay_hia
 test rax,rax
 jnz wpa_replay_error
 mov rsi,[rsp+904]
 lea rdi,[rsp+576]
 mov ecx,10
 rep movsq
""")
    source = replace_once(source,
        "wpa_replay_error:\n mov [rbx+272],rax\n",
        """wpa_replay_error:
 mov [rbx+272],rax
 cmp rax,8
 jne wpav2_replay_other_error
 mov rdx,[rsp+904]
 test rdx,rdx
 jz wpa_invariant
 movabs rcx,0x3230305344524157
 cmp [rdx],rcx
 jne wpa_invariant
 mov rcx,[rdx+8]
 cmp rcx,320
 jb wpa_invariant
 cmp rcx,[rsp+912]
 ja wpa_invariant
 mov [rbx+280],rdx
 mov rdx,[rsp+912]
 mov [rbx+288],rdx
 mov [rbx+296],rcx
 movabs rdx,0x32304e574f444157
 mov [rbx+304],rdx
 mov qword ptr [rsp+904],0
 movabs rax,SEMANTICTAG+9
 jmp wpa_failure
wpav2_replay_other_error:
""")
    source = replace_once(source,
        "wpa_free_history:\n cmp qword ptr [rsp+128],0\n",
        """wpa_free_history:
 cmp qword ptr [rsp+904],0
 je wpav2_free_history
 mov rdi,[rsp+904]
 mov rsi,[rsp+912]
 mov eax,11
 syscall
wpav2_free_history:
 cmp qword ptr [rsp+128],0
""")
    source = replace_once(source, ".section .rodata\n",
                          RELEASE + "\n.section .rodata\n")
    return source.encode()


def constructor():
    pinned(V1 / "authoring/generate_emitter.py", GENERATOR_BLOB)
    spec = importlib.util.spec_from_file_location(
        "trnm_automatic_v2_constructor_template",
        V1 / "authoring/generate_emitter.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.HERE = HERE
    module.REQUEST = REQUEST
    return module


def reference(retained=None):
    return constructor().reference(retained)


def generate():
    source = constructor().generate().decode()
    return replace_once(source,
        "trnm_worker_private_automatic_constructor_v1\n",
        "trnm_worker_private_automatic_constructor_v2\n").encode()


RELEASE = """
/* Result ownership is move-only. The caller must serialize access and must
 * release an owned diagnostic before reusing the result for another call.
 * An already released or non-diagnostic v2 result is an idempotent no-op. */
.globl trnm_worker_private_automatic_diagnostic_release_v2
.type trnm_worker_private_automatic_diagnostic_release_v2,@function
trnm_worker_private_automatic_diagnostic_release_v2:
 test rdi,rdi
 jz wpav2_release_bad
 movabs rax,0x32304f5455415057
 cmp [rdi],rax
 jne wpav2_release_bad
 cmp qword ptr [rdi+8],2
 jne wpav2_release_bad
 cmp qword ptr [rdi+312],0
 jne wpav2_release_bad
 mov rax,[rdi+280]
 or rax,[rdi+288]
 or rax,[rdi+296]
 or rax,[rdi+304]
 jz wpav2_release_ok
 cmp qword ptr [rdi+24],3
 jne wpav2_release_bad
 cmp qword ptr [rdi+32],9
 jne wpav2_release_bad
 movabs rax,0x32304e574f444157
 cmp [rdi+304],rax
 jne wpav2_release_bad
 mov rax,[rdi+280]
 test rax,rax
 jz wpav2_release_bad
 test rax,4095
 jnz wpav2_release_bad
 mov rsi,[rdi+288]
 cmp rsi,320
 jb wpav2_release_bad
 cmp rsi,67109184
 ja wpav2_release_bad
 mov rdx,[rdi+296]
 cmp rdx,320
 jb wpav2_release_bad
 cmp rdx,rsi
 ja wpav2_release_bad
 mov r8,rdi
 mov rdi,rax
 mov eax,11
 syscall
 test rax,rax
 js wpav2_release_errno
 mov qword ptr [r8+280],0
 mov qword ptr [r8+288],0
 mov qword ptr [r8+296],0
 mov qword ptr [r8+304],0
wpav2_release_ok:
 xor eax,eax
 ret
wpav2_release_bad:
 movabs rax,ABITAG+3
 ret
wpav2_release_errno:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 ret
.size trnm_worker_private_automatic_diagnostic_release_v2,.-trnm_worker_private_automatic_diagnostic_release_v2
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    assembly = adapter()
    adapter_path = HERE / "adapter_linux_x64.S"
    if args.check:
        if adapter_path.read_bytes() != assembly:
            raise ValueError("v2 adapter is stale")
    else:
        adapter_path.write_bytes(assembly)
    emitter = generate()
    emitter_path = HERE / "owner_emitter.hepta"
    if args.check:
        if emitter_path.read_bytes() != emitter:
            raise ValueError("v2 owner constructor is stale")
    else:
        emitter_path.write_bytes(emitter)
