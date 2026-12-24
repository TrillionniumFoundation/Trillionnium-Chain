"""Compose the reviewed ingress snapshot ABI around the unchanged typed reader.

This is build-time source construction, not an HIA business implementation.
The added SHA-256 operation is linked from genuine HIA source. The exact base
adapter is retained and every source edit has a single, checked anchor.
"""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parents[1]
BASE = HERE.parent / "worker_journal_typed_read/adapter_linux_x64.S"
BASE_SHA256 = "ff3787342ad295b462d83612e08eaa9777e35f1c359472a2f8c608b11a9a5fde"


def compose():
    raw = BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASE_SHA256:
        raise ValueError("Typed-reader adapter changed; snapshot composition needs review")
    source = raw.decode()

    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError("Snapshot source anchor is missing or ambiguous: " + old[:80])
        source = source.replace(old, new)

    begin = source.index(".globl trnm_worker_journal_typed_read_ack_v1\n")
    end = source.index(".globl trnm_worker_journal_typed_read_ingress_v1\n")
    replace(source[begin:end], "")
    replace(" sub rsp,640\n", " sub rsp,2048\n")
    replace("wjt_owner_round:\n", "wjt_owner_round:\n add rax,40\n jc wjt_component_failure\n")
    replace("wjt_all_records_decoded:\n", """wjt_all_records_decoded:
 /* Raw bytes remain owned here. Hash only after every typed record succeeded.
  * The first digest slot is a zero comparison value; f0 writes actual SHA-256
  * into its second slot. All hash scratch and unpublished result are private.
  */
 lea rdi,[rbp-704]
 xor eax,eax
 mov ecx,8
 cld
 rep stosq
 mov rdi,[rbp-80]
 mov rsi,[rbp-88]
 lea rdx,[rbp-704]
 mov ecx,64
 lea r8,[rbp-1920]
 mov r9d,1208
 call wjt_digest
 cmp rax,1
 ja wjt_component_failure
 mov rdi,[rbp-144]
 add rdi,[rbp-192]
 lea rsi,[rbp-672]
 mov ecx,4
 cld
 rep movsq
 movabs rax,0x0031304e53494a57
 mov [rdi],rax
""")
    replace("/* The raw reader owner still exists here. Future snapshot hashing must be\n * composed after this label, never before the last successful typed decode.\n */",
            "/* The raw reader remains live until the complete typed decode and HIA\n * SHA-256 operation finish. The immutable view excludes its private digest tail.\n */")
    replace('.include "normal_linux_x64.inc"\n', """
/* Only live snapshot owners from this library are valid. The fixed 32-byte
 * output is disjoint from the immutable owner and its borrowed views.
 */
.globl trnm_worker_journal_typed_read_digest_v1
.type trnm_worker_journal_typed_read_digest_v1,@function
trnm_worker_journal_typed_read_digest_v1:
 test rsi,rsi
 jz wjt_bad_argument
 test rdi,rdi
 jz wjt_bad_owner
 movabs rax,BLOBMAGIC
 cmp [rdi],rax
 jne wjt_bad_owner
 cmp qword ptr [rdi+16],2
 jne wjt_bad_owner
 mov rdx,[rdi+8]
 add rdx,rdi
 movabs rax,0x0031304e53494a57
 cmp [rdx+32],rax
 jne wjt_bad_owner
 mov rax,[rdx]
 mov [rsi],rax
 mov rax,[rdx+8]
 mov [rsi+8],rax
 mov rax,[rdx+16]
 mov [rsi+16],rax
 mov rax,[rdx+24]
 mov [rsi+24],rax
 xor eax,eax
 ret
.size trnm_worker_journal_typed_read_digest_v1,.-trnm_worker_journal_typed_read_digest_v1
""")
    source = source.replace("trnm_worker_journal_typed_read_", "trnm_worker_journal_ingress_snapshot_")
    source = source.replace("trnm_worker_journal_ingress_snapshot_ingress_v1",
                            "trnm_worker_journal_ingress_snapshot_read_v1")
    source = source.replace("trnm_worker_journal_ingress_snapshot_snapshot_v1",
                            "trnm_worker_journal_ingress_snapshot_metadata_v1")
    return source.encode()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = HERE / "adapter_linux_x64.S"
    value = compose()
    if args.check:
        if path.read_bytes() != value:
            raise ValueError("Retained snapshot adapter differs from checked composition")
    else:
        path.write_bytes(value)
