"""Derive raw/typed suspended platform sequencing from frozen complete owners.

All business admission, templates, records and encoding still call the existing
genuine HIA objects. Only owned frames, clock suspension and cleanup change.
"""
from hashlib import sha256
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RAW_SHA256 = "5ba5b447dcd3a216899bcbb2971352637a7b297c48b1a925e89049accb2b7f62"
TYPED_SHA256 = "f942943d6b4420c7711c4d1d4bd3c874fb68299ec90624e186058b919098d066"


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Manual continuation derivation is not unique: " + repr(old))
    return source.replace(old, new, 1)


def pinned(relative, expected):
    raw = (HERE.parent / relative).read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("Frozen manual platform source changed: " + relative)
    return raw.decode()


def adapter():
    raw = pinned("worker_private_manual_append/adapter_linux_x64.S", RAW_SHA256)
    typed = pinned("worker_private_manual_submission/adapter_linux_x64.S", TYPED_SHA256)
    header = raw.split('.include "owner_context.S"', 1)[0]
    header += ".set INVARIANTTAG,0x700000000\n"
    header += (".hidden wpm_context,wpm_context_acquire,wpm_context_release\n"
               ".hidden wpm_file_metadata,wpm_file_close,wpm_create_dirs,wpm_path_parent\n"
               ".hidden wpm_policy_hia,wms_prepare_hia,wms_record_hia,wms_template_hia,wms_encode_hia\n")
    body = raw.split(" lea rdi,[rsp+160]\n", 1)[1]
    body = "wmc_raw_begin:\n lea rdi,[rsp+160]\n" + body
    body = once(body,
        " mov qword ptr [r9+16],1\n", " mov qword ptr [rbx+16],1\n")
    body = once(body,
        "wpm_after_parent:\n mov rbx,[rsp+40]\n mov qword ptr [rbx+16],3\n mov rdi,[rsp]\n",
        "wpm_after_parent:\n mov rbx,[rsp+40]\n mov qword ptr [rbx+16],3\n"
        " mov qword ptr [rbp+3024],2\n jmp wmc_exit\n"
        "wmc_raw_resources:\n mov rdi,[rsp]\n")
    body = once(body,
        " mov qword ptr [rbx+104],1\nwpm_success:\n",
        " mov qword ptr [rbx+104],1\n mov rdi,[rsp+56]\n"
        " call wpm_file_close\n mov [rbx+80],rax\n"
        " mov qword ptr [rsp+56],-1\nwpm_success:\n")
    body = once(body,
        " mov qword ptr [rbx+16],20\n xor eax,eax\n jmp wpm_failure\n",
        " mov qword ptr [rbx+16],20\n mov qword ptr [rbp+3024],5\n"
        " cmp qword ptr [rbp+3016],2\n jne wmc_exit\n"
        " mov qword ptr [rbp+2320],7\n jmp wmc_exit\n")
    body = body.split(" /* Exact drop order: parent temporary, file, local lock;", 1)[0]
    body += (" mov rax,[rbp+120]\n mov [rbp+2328],rax\n"
             " mov qword ptr [rbp+3024],1\n cmp qword ptr [rbp+3040],0\n"
             " je wmc_exit\n mov qword ptr [rbp+3024],4\n jmp wmc_exit\n")
    helpers = raw.split("/* Internal helper addresses include the caller's return slot. */\n", 1)[1]
    helpers = helpers.split('.include "directory_helpers.inc"', 1)[0]
    helpers = re.sub(r"\[rsp\+(\d+)\]", lambda m: "[rbp+" + str(int(m[1]) - 8) + "]", helpers)
    body = body.replace("[rsp", "[rbp")
    body = body.replace("call wjl_parent_length", "call wpm_path_parent")
    body = body.replace("call wjl_create_dirs", "call wpm_create_dirs")
    names = set(re.findall(r"^(wpm_\w+):", body + helpers, re.M)) | {"wpm_empty", "wpm_lf"}
    for name in sorted(names, key=len, reverse=True):
        body = re.sub(r"\b" + name + r"\b", name.replace("wpm_", "wmc_raw_", 1), body)
        helpers = re.sub(r"\b" + name + r"\b", name.replace("wpm_", "wmc_raw_", 1), helpers)

    part = typed.split(" mov rsi,[rsp+32]\n", 1)[1]
    part = "wmc_typed_begin:\n mov rsi,[rsp+32]\n" + part
    part = once(part,
        " lea rdi,[rbx+64]\n call trnm_worker_now_ms_v1\n test rax,rax\n jnz wms_failure\n",
        " mov qword ptr [rbp+3024],3\n mov qword ptr [rbp+3064],1\n"
        " jmp wmc_exit\nwmc_typed_record:\n")
    start = " /* Raw append owns every original file, privacy, size and durability rule. */\n"
    end = "wms_bad_context:\n"
    before, following = part.split(start, 1)
    _, following = following.split(end, 1)
    part = before + (
        " mov qword ptr [rbx+16],6\n mov rax,[rsp+128]\n add rax,16\n"
        " mov [rbp+24],rax\n mov rax,[rsp+200]\n mov [rbp+32],rax\n"
        " lea rbx,[rbp+2048]\n jmp wmc_raw_begin\n" + end + following)
    part = part.split(" mov rdi,[rsp+128]\n test rdi,rdi\n jz wms_unmap_record\n", 1)[0]
    part += (" mov [rbp+120],rax\n mov qword ptr [rbp+3024],1\n jmp wmc_exit\n")
    part = re.sub(r"\[rsp(?:\+(\d+))?\]",
                  lambda m: "[rbp+" + str(1024 + int(m[1] or 0)) + "]", part)
    typed_map = typed.split(".type wms_map,@function\n", 1)[1].split('.section .note.GNU-stack', 1)[0]
    names = set(re.findall(r"^(wms_\w+):", part + typed_map, re.M))
    for name in sorted(names, key=len, reverse=True):
        part = re.sub(r"\b" + name + r"\b", name.replace("wms_", "wmc_typed_", 1), part)
        typed_map = re.sub(r"\b" + name + r"\b", name.replace("wms_", "wmc_typed_", 1), typed_map)
    if "[rsp" in body + helpers + part or "call trnm_worker_" in body + part:
        raise ValueError("Manual continuation retained a stack loan or complete legacy/clock call")
    return (header + (HERE / "control_linux_x64.S").read_text() + "\n" + body + "\n" + helpers
            + "\n" + part + "\n" + typed_map
            + '.section .rodata\nwmc_raw_empty: .byte 0\nwmc_raw_lf: .byte 10\n'
            + '.section .note.GNU-stack,"",@progbits\n').encode()
