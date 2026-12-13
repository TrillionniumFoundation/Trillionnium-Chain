"""Derive a suspendable platform owner from the frozen complete v2 owner.

Only platform custody, ABI frames and the Rust clock boundary change here.
All admission/replay/hash/record/capacity decisions keep their actual HIA calls.
"""
from pathlib import Path
import re

from hia.platform.worker_private_automatic_submission_v2 import generate_owner

HERE = Path(__file__).resolve().parent


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Continuation derivation is not unique: " + repr(old))
    return source.replace(old, new, 1)


def adapter():
    original = generate_owner.adapter().decode()
    frozen = generate_owner.HERE / "adapter_linux_x64.S"
    if frozen.read_text() != original:
        raise ValueError("Frozen complete v2 adapter differs from its pinned derivation")
    header, rest = original.split(".section .text\n", 1)
    _, body = rest.split(" lea rdi,[rsp+160]\n", 1)
    body = "wpa_begin_admission:\n lea rdi,[rsp+160]\n" + body
    body, _ = body.split(".size trnm_worker_private_automatic_submission_v2,", 1)
    # Suspend before acquiring the native context. The caller must acquire the
    # one real Rust guard before entering the acquire continuation.
    body = once(body,
        "wpa_after_parent:\n mov qword ptr [rbx+16],3\n mov rdi,[rsp]\n",
        "wpa_after_parent:\n mov qword ptr [rbx+16],3\n"
        " mov qword ptr [rbp+2640],2\n jmp wpa_exit\n"
        "wpa_continue_resources:\n mov rdi,[rsp]\n")
    # Commitment has completed. No native clock is called and no borrowed
    # stack frame survives this return. Resume receives the actual Rust u128.
    body = once(body,
        " mov qword ptr [rbx+16],15\n lea rdi,[rbx+192]\n"
        " call trnm_worker_now_ms_v1\n test rax,rax\n jnz wpa_failure\n",
        " mov qword ptr [rbx+16],15\n mov qword ptr [rbp+2640],3\n"
        " jmp wpa_exit\nwpa_continue_record:\n")
    body = once(body,
        " mov qword ptr [rbx+16],25\n xor eax,eax\n jmp wpa_failure\n",
        " mov qword ptr [rbx+16],25\n mov qword ptr [rbp+2640],5\n"
        " jmp wpa_exit\n")
    # The original successful File::open(parent)?.sync_all()? temporary drops
    # at that statement, before the returned salt String is constructed. On
    # parent-sync error, keep the temporary for the live Rust error factory.
    body = once(body, " mov qword ptr [rbx+112],1\nwpa_success:\n",
        " mov qword ptr [rbx+112],1\n mov rdi,[rsp+56]\n"
        " call wpm_file_close\n mov [rbx+88],rax\n"
        " mov qword ptr [rsp+56],-1\nwpa_success:\n")
    # The same-invocation diagnostic remains owned by the live continuation;
    # it is not detached as a post-cleanup v2 result mapping.
    body = once(body, " mov qword ptr [rsp+904],0\n", "")
    cleanup = " /* Parent temporary drops first; memory owners then end their loans before\n"
    body, _ = body.split(cleanup, 1)
    body += (
        " mov qword ptr [rbp+2640],1\n"
        " cmp qword ptr [rbp+2656],0\n je wpa_exit\n"
        " mov qword ptr [rbp+2640],4\n"
        "wpa_exit:\n xor eax,eax\n RESTORE 56\n"
    )
    # The former stack locals become an owned anonymous mapping. RBP is
    # callee-saved across every frozen platform helper and genuine HIA kernel.
    body = body.replace("[rsp", "[rbp")
    helpers = original.split("/* These helper offsets include the helper's pushed return address. */\n", 1)[1]
    helpers = helpers.split(generate_owner.RELEASE.strip().splitlines()[0], 1)[0]
    # The v2 release insertion follows wpa_map and precedes .rodata. Trim by
    # its explicit global declaration rather than accepting extra functions.
    helpers = helpers.split("/* Result ownership is move-only.", 1)[0]
    helpers = re.sub(r"\[rsp\+(\d+)\]", lambda m: "[rbp+" + str(int(m[1]) - 8) + "]", helpers)
    if "[rsp" in helpers or "trnm_worker_now_ms_v1\n" in body:
        raise ValueError("Continuation retained a stack loan or a native clock call")
    control = (HERE / "control_linux_x64.S").read_text()
    return (header + control + "\n.type wpa_begin_admission,@function\n" + body
            + ".size wpa_begin_admission,.-wpa_begin_admission\n\n" + helpers
            + '.section .rodata\nwpa_empty: .byte 0\nwpa_lf: .byte 10\n'
            + '.section .note.GNU-stack,"",@progbits\n').encode()
