/* Complete closed typed journal read owner.
 * The new same-byte reader completes admission before genuine HIA planning and
 * AckRecord/MessageIngressRecord decoding. ISA owns platform allocation only.
 */
.intel_syntax noprefix
.text
.include "reader_offsets.inc"
.set ABITAG,0x400000000
.set ALLOCTAG,0x500000000
.set JSONTAG,0x900000000
.set BLOBMAGIC,0x0031304452544a57
.set ERRORMAGIC,0x0033524553494a57
.set ACKMAGIC,0x3130524b43414a57
.set INGRESMAGIC,0x313044474e494a57

.macro SAVE amount
 push rbx
 push rbp
 push r12
 push r13
 push r14
 push r15
 sub rsp,\amount
.endm
.macro RESTORE amount
 add rsp,\amount
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbp
 pop rbx
 ret
.endm

.globl trnm_worker_journal_ingress_snapshot_read_v3
.type trnm_worker_journal_ingress_snapshot_read_v3,@function
trnm_worker_journal_ingress_snapshot_read_v3:
 test r9,r9
 jz wjt_bad_argument
 mov r10,r9
 mov r9,r8
 mov r8d,2
 jmp wjt_read
.size trnm_worker_journal_ingress_snapshot_read_v3,.-trnm_worker_journal_ingress_snapshot_read_v3

/* Locals are private; no unpublished owner ever escapes. Every selected HIA
 * f0 has the six-scalar readbuf/mutbuf/mutbuf ABI, with exact object provenance.
 */
wjt_read:
 test r9,r9
 jz wjt_bad_argument
 test rdx,rdx
 jz wjt_bad_argument
 test rcx,rcx
 jz wjt_bad_argument
 test rsi,rsi
 js wjt_bad_argument
 test rdi,rdi
 jnz wjt_read_admitted
 test rsi,rsi
 jnz wjt_bad_argument
wjt_read_admitted:
 push rbp
 mov rbp,rsp
 sub rsp,2048
 mov [rbp-2000],r9
 mov qword ptr [rbp-2008],0
 mov qword ptr [rbp-2016],0
 mov [rbp-2024],r10
 mov qword ptr [rbp-2032],0
 mov [rbp-8],rbx
 mov [rbp-16],r12
 mov [rbp-24],r13
 mov [rbp-32],r14
 mov [rbp-40],r15
 mov [rbp-48],rdx
 mov [rbp-56],rcx
 mov [rbp-64],r8
 mov [rbp-216],rdi
 mov [rbp-224],rsi
 mov qword ptr [rbp-72],0
 mov qword ptr [rbp-80],0
 mov qword ptr [rbp-88],0
 mov qword ptr [rbp-96],0
 mov qword ptr [rbp-112],0
 mov qword ptr [rbp-128],0
 mov qword ptr [rbp-144],0
 mov qword ptr [rbp-200],0
 mov rdi,rcx
 xor eax,eax
 mov ecx,40
 cld
 rep stosq
 mov rdx,[rbp-56]
 movabs rax,ERRORMAGIC
 mov [rdx],rax
 mov [rdx+8],r8
 movabs rax,ACKMAGIC
 cmp r8,1
 je wjt_decoder_magic
 movabs rax,INGRESMAGIC
wjt_decoder_magic:
 mov [rbp-232],rax
 mov rdi,[rbp-216]
 mov rsi,[rbp-224]
 lea rdx,[rbp-72]
 mov rcx,[rbp-56]
 add rcx,48
 call wjt_reader_read_raw
 test rax,rax
 jnz wjt_reader_failure
 mov rdi,[rbp-72]
 lea rsi,[rbp-448]
 call wjt_reader_snapshot
 test rax,rax
 jnz wjt_component_failure
 mov rdi,[rbp-72]
 lea rsi,[rbp-80]
 lea rdx,[rbp-88]
 call wjt_reader_view
 test rax,rax
 jnz wjt_component_failure
 mov rax,[rbp-416]
 cmp rax,100000
 ja wjt_component_failure
 mov [rbp-160],rax
 imul rax,rax,24
 add rax,64
 mov [rbp-104],rax
 mov rdi,rax
 call wjt_allocate
 cmp rax,-4095
 jae wjt_allocation_failure
 mov [rbp-96],rax
 mov rdi,[rbp-80]
 mov rsi,[rbp-88]
 mov rdx,rax
 mov rcx,[rbp-104]
 lea r8,[rbp-512]
 mov r9d,64
 call wjt_plan
 test rax,rax
 jnz wjt_component_failure
 mov rbx,[rbp-96]
 movabs rax,0x3153454e494c4a57
 cmp [rbx],rax
 jne wjt_component_failure
 mov rax,[rbp-160]
 cmp [rbx+8],rax
 jne wjt_component_failure
 mov rax,[rbp-88]
 cmp [rbx+24],rax
 jne wjt_component_failure
 mov rax,[rbp-104]
 cmp [rbx+40],rax
 jne wjt_component_failure
 mov rax,[rbx+16]
 cmp rax,[rbp-88]
 ja wjt_component_failure
 mov [rbp-168],rax
 add rax,2048
 mov [rbp-208],rax
 mov rax,[rbx+32]
 mov [rbp-176],rax
 cmp qword ptr [rbp-160],0
 je wjt_owner_allocate
 mov rdi,[rbp-208]
 mov [rbp-120],rdi
 call wjt_allocate
 cmp rax,-4095
 jae wjt_allocation_failure
 mov [rbp-112],rax
 mov rdi,[rbp-208]
 mov [rbp-136],rdi
 call wjt_allocate
 cmp rax,-4095
 jae wjt_allocation_failure
 mov [rbp-128],rax
wjt_owner_allocate:
 mov rax,[rbp-160]
 imul rax,rax,40
 add rax,160
 mov [rbp-192],rax
 mov rdx,[rbp-160]
 test rdx,rdx
 jz wjt_owner_round
 imul rdx,rdx,2055
 add rax,rdx
 jc wjt_component_failure
 add rax,[rbp-88]
 jc wjt_component_failure
wjt_owner_round:
 add rax,40
 jc wjt_component_failure
 add rax,4095
 jc wjt_component_failure
 and rax,-4096
 mov [rbp-152],rax
 mov rdi,rax
 call wjt_allocate
 cmp rax,-4095
 jae wjt_allocation_failure
 mov [rbp-144],rax
 mov qword ptr [rbp-184],0
wjt_next_record:
 mov rax,[rbp-184]
 cmp rax,[rbp-160]
 je wjt_all_records_decoded
 imul rax,rax,24
 mov rbx,[rbp-96]
 lea rbx,[rbx+rax+64]
 mov rax,[rbx]
 mov [rbp-240],rax
 mov rdx,[rbx+8]
 mov [rbp-248],rdx
 add rax,rdx
 jc wjt_component_failure
 cmp rax,[rbp-88]
 ja wjt_component_failure
 cmp rdx,[rbp-168]
 ja wjt_component_failure
 mov rax,[rbx+16]
 test rax,rax
 jz wjt_component_failure
 cmp rax,[rbp-176]
 ja wjt_component_failure
 mov [rbp-256],rax
 mov rdi,[rbp-80]
 add rdi,[rbp-240]
 mov rsi,[rbp-248]
 mov rdx,[rbp-128]
 mov rcx,[rbp-208]
 mov r8,[rbp-112]
 mov r9,[rbp-208]
 cmp qword ptr [rbp-64],1
 jne wjt_call_ingress
 call wjt_ack
 jmp wjt_decoded
wjt_call_ingress:
 call wjt_ingress
wjt_decoded:
 mov rdx,rax
 shr rdx,32
 test rdx,rdx
 jnz wjt_component_failure
 cmp eax,100
 je wjt_component_failure
 mov [rbp-264],rax
 mov rbx,[rbp-128]
 cmp [rbx+40],rax
 jne wjt_component_failure
 mov rax,[rbp-232]
 cmp [rbx],rax
 jne wjt_component_failure
 mov rax,[rbx+8]
 cmp rax,256
 jb wjt_component_failure
 cmp rax,[rbp-208]
 ja wjt_component_failure
 mov rdx,[rbp-248]
 add rdx,2048
 cmp rax,rdx
 ja wjt_component_failure
 cmp qword ptr [rbp-264],0
 jne wjt_typed_failure
 mov [rbp-272],rax
 mov rdx,[rbp-192]
 add rdx,7
 and rdx,-8
 mov rcx,rdx
 add rcx,rax
 jc wjt_component_failure
 cmp rcx,[rbp-152]
 ja wjt_component_failure
 mov [rbp-192],rcx
 mov r12,rdx
 mov rbx,[rbp-144]
 mov rax,[rbp-184]
 imul rax,rax,40
 lea rdi,[rbx+rax+160]
 mov rax,[rbp-256]
 mov [rdi],rax
 mov rax,[rbp-240]
 mov [rdi+8],rax
 mov rax,[rbp-248]
 mov [rdi+16],rax
 mov [rdi+24],r12
 mov rax,[rbp-272]
 mov [rdi+32],rax
 lea rdi,[rbx+r12]
 mov rsi,[rbp-128]
 mov rcx,[rbp-272]
 rep movsb
 inc qword ptr [rbp-184]
 jmp wjt_next_record

/* The raw reader remains live until the complete typed decode and HIA
 * SHA-256 operation finish. The immutable view excludes its private digest tail.
 */
wjt_all_records_decoded:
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
 movabs rax,0x0033304e53494a57
 mov [rdi],rax
 mov rbx,[rbp-144]
 movabs rax,BLOBMAGIC
 mov [rbx],rax
 mov rax,[rbp-192]
 mov [rbx+8],rax
 mov rax,[rbp-64]
 mov [rbx+16],rax
 mov rax,[rbp-160]
 mov [rbx+24],rax
 imul rdx,rax,40
 add rdx,160
 mov [rbx+64],rdx
 mov rax,[rbp-88]
 mov [rbx+32],rax
 mov rax,[rbp-176]
 mov [rbx+40],rax
 mov qword ptr [rbx+48],160
 mov qword ptr [rbx+56],40
 mov qword ptr [rbx+72],256
 mov qword ptr [rbx+80],67108864
 mov qword ptr [rbx+88],100000
 mov qword ptr [rbx+96],1
 mov rax,[rbp-152]
 mov [rbx+104],rax
 mov rax,[rbp-408]
 mov [rbx+112],rax
 mov rax,[rbp-392]
 mov [rbx+120],rax
 mov rax,[rbp-384]
 mov [rbx+128],rax
 jmp wjt_cleanup

wjt_reader_failure:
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
wjt_typed_failure:
 cmp qword ptr [rbx+8],256
 jne wjt_component_failure
 mov rdx,[rbp-56]
 mov qword ptr [rdx+16],2
 mov rax,[rbp-256]
 mov [rdx+24],rax
 mov rax,[rbp-240]
 mov [rdx+32],rax
 mov rax,[rbp-248]
 mov [rdx+40],rax
 lea rdi,[rdx+64]
 mov rsi,rbx
 mov ecx,32
 rep movsq
 /* The first failed decoder and its scratch are still live here. */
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
 movabs rax,0x33304f4544494a57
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
wjt_allocation_failure:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 jmp wjt_private_failure
wjt_component_failure:
 movabs rax,ABITAG+4
wjt_private_failure:
 mov [rbp-200],rax
 mov rdx,[rbp-56]
 mov qword ptr [rdx+16],3
wjt_cleanup:
 mov rdi,[rbp-96]
 test rdi,rdi
 jz wjt_cleanup_scratch
 mov rsi,[rbp-104]
 mov eax,11
 syscall
 test rax,rax
 jnz wjt_cleanup_abort
wjt_cleanup_scratch:
 mov rdi,[rbp-112]
 test rdi,rdi
 jz wjt_cleanup_output
 mov rsi,[rbp-120]
 mov eax,11
 syscall
 test rax,rax
 jnz wjt_cleanup_abort
wjt_cleanup_output:
 mov rdi,[rbp-128]
 test rdi,rdi
 jz wjt_cleanup_raw
 mov rsi,[rbp-136]
 mov eax,11
 syscall
 test rax,rax
 jnz wjt_cleanup_abort
wjt_cleanup_raw:
 mov rdi,[rbp-72]
 test rdi,rdi
 jz wjt_cleanup_complete
 call wjt_reader_release
 test rax,rax
 jnz wjt_cleanup_abort
wjt_cleanup_complete:
 cmp qword ptr [rbp-200],0
 jne wjt_unpublish
 mov rdi,[rbp-144]
 mov rsi,[rbp-152]
 mov edx,1
 mov eax,10
 syscall
 cmp rax,-4095
 jae wjt_protection_failure
 mov rdx,[rbp-48]
 mov rax,[rbp-144]
 mov [rdx],rax
 jmp wjt_return
wjt_protection_failure:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 mov [rbp-200],rax
 mov rdx,[rbp-56]
 mov qword ptr [rdx+16],3
wjt_unpublish:
 mov rdi,[rbp-144]
 test rdi,rdi
 jz wjt_return
 mov rsi,[rbp-152]
 mov eax,11
 syscall
 test rax,rax
 jnz wjt_cleanup_abort
wjt_return:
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
 mov rbx,[rbp-8]
 mov r12,[rbp-16]
 mov r13,[rbp-24]
 mov r14,[rbp-32]
 mov r15,[rbp-40]
 leave
 ret
wjt_cleanup_abort:
 call abort@PLT
 ud2

/* Private native allocation, no caller-selected callbacks or code pointers. */
wjt_allocate:
 mov rsi,rdi
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 ret

.globl trnm_worker_journal_ingress_snapshot_view_v3
.type trnm_worker_journal_ingress_snapshot_view_v3,@function
trnm_worker_journal_ingress_snapshot_view_v3:
 test rsi,rsi
 jz wjt_bad_argument
 test rdx,rdx
 jz wjt_bad_argument
 test rdi,rdi
 jz wjt_bad_owner
 movabs rax,BLOBMAGIC
 cmp [rdi],rax
 jne wjt_bad_owner
 mov rax,[rdi+8]
 mov [rsi],rdi
 mov [rdx],rax
 xor eax,eax
 ret
.size trnm_worker_journal_ingress_snapshot_view_v3,.-trnm_worker_journal_ingress_snapshot_view_v3

.globl trnm_worker_journal_ingress_snapshot_metadata_v3
.type trnm_worker_journal_ingress_snapshot_metadata_v3,@function
trnm_worker_journal_ingress_snapshot_metadata_v3:
 test rsi,rsi
 jz wjt_bad_argument
 test rdi,rdi
 jz wjt_bad_owner
 movabs rax,BLOBMAGIC
 cmp [rdi],rax
 jne wjt_bad_owner
 xchg rdi,rsi
 mov ecx,20
 cld
 rep movsq
 xor eax,eax
 ret
.size trnm_worker_journal_ingress_snapshot_metadata_v3,.-trnm_worker_journal_ingress_snapshot_metadata_v3

.globl trnm_worker_journal_ingress_snapshot_record_v3
.type trnm_worker_journal_ingress_snapshot_record_v3,@function
trnm_worker_journal_ingress_snapshot_record_v3:
 test rdx,rdx
 jz wjt_bad_argument
 test rdi,rdi
 jz wjt_bad_owner
 movabs rax,BLOBMAGIC
 cmp [rdi],rax
 jne wjt_bad_owner
 cmp rsi,[rdi+24]
 jae wjt_record_range
 imul rsi,rsi,40
 lea rsi,[rdi+rsi+160]
 mov rax,[rsi+24]
 add rax,rdi
 mov [rdx],rax
 mov rax,[rsi+32]
 mov [rdx+8],rax
 mov rax,[rsi]
 mov [rdx+16],rax
 mov rax,[rsi+8]
 mov [rdx+24],rax
 mov rax,[rsi+16]
 mov [rdx+32],rax
 xor eax,eax
 ret
.size trnm_worker_journal_ingress_snapshot_record_v3,.-trnm_worker_journal_ingress_snapshot_record_v3

.globl trnm_worker_journal_ingress_snapshot_release_v3
.type trnm_worker_journal_ingress_snapshot_release_v3,@function
trnm_worker_journal_ingress_snapshot_release_v3:
 test rdi,rdi
 jz wjt_bad_owner
 movabs rax,BLOBMAGIC
 cmp [rdi],rax
 jne wjt_bad_owner
 mov rsi,[rdi+104]
 mov eax,11
 syscall
 cmp rax,-4095
 jae wjt_release_error
 xor eax,eax
 ret
wjt_release_error:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 ret
.size trnm_worker_journal_ingress_snapshot_release_v3,.-trnm_worker_journal_ingress_snapshot_release_v3
wjt_bad_argument:
 movabs rax,ABITAG+1
 ret
wjt_bad_owner:
 movabs rax,ABITAG+2
 ret
wjt_record_range:
 movabs rax,ABITAG+3
 ret


/* Only live snapshot owners from this library are valid. The fixed 32-byte
 * output is disjoint from the immutable owner and its borrowed views.
 */
.globl trnm_worker_journal_ingress_snapshot_digest_v3
.type trnm_worker_journal_ingress_snapshot_digest_v3,@function
trnm_worker_journal_ingress_snapshot_digest_v3:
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
 movabs rax,0x0033304e53494a57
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
.size trnm_worker_journal_ingress_snapshot_digest_v3,.-trnm_worker_journal_ingress_snapshot_digest_v3
/* These APIs accept only a live diagnostic produced by this image. */
.globl trnm_worker_journal_ingress_snapshot_diagnostic_view_v3
.type trnm_worker_journal_ingress_snapshot_diagnostic_view_v3,@function
trnm_worker_journal_ingress_snapshot_diagnostic_view_v3:
 test rsi,rsi
 jz wjt_bad_argument
 test rdx,rdx
 jz wjt_bad_argument
 test rdi,rdi
 jz wjt_bad_owner
 movabs rax,0x33304f4544494a57
 cmp [rdi],rax
 jne wjt_bad_owner
 lea rax,[rdi+64]
 mov [rsi],rax
 mov rax,[rdi+16]
 mov [rdx],rax
 xor eax,eax
 ret
.size trnm_worker_journal_ingress_snapshot_diagnostic_view_v3,.-trnm_worker_journal_ingress_snapshot_diagnostic_view_v3

.globl trnm_worker_journal_ingress_snapshot_diagnostic_context_v3
.type trnm_worker_journal_ingress_snapshot_diagnostic_context_v3,@function
trnm_worker_journal_ingress_snapshot_diagnostic_context_v3:
 test rsi,rsi
 jz wjt_bad_argument
 test rdi,rdi
 jz wjt_bad_owner
 movabs rax,0x33304f4544494a57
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
.size trnm_worker_journal_ingress_snapshot_diagnostic_context_v3,.-trnm_worker_journal_ingress_snapshot_diagnostic_context_v3

.globl trnm_worker_journal_ingress_snapshot_diagnostic_release_v3
.type trnm_worker_journal_ingress_snapshot_diagnostic_release_v3,@function
trnm_worker_journal_ingress_snapshot_diagnostic_release_v3:
 test rdi,rdi
 jz wjt_bad_owner
 movabs rax,0x33304f4544494a57
 cmp [rdi],rax
 jne wjt_bad_owner
 mov rsi,[rdi+8]
 mov eax,11
 syscall
 cmp rax,-4095
 jae wjt_release_error
 xor eax,eax
 ret
.size trnm_worker_journal_ingress_snapshot_diagnostic_release_v3,.-trnm_worker_journal_ingress_snapshot_diagnostic_release_v3

/* Original UTF-8 bytes remain in their actual failed reader allocation. */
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

.globl trnm_worker_journal_ingress_snapshot_utf8_view_v3
.type trnm_worker_journal_ingress_snapshot_utf8_view_v3,@function
trnm_worker_journal_ingress_snapshot_utf8_view_v3:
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
.size trnm_worker_journal_ingress_snapshot_utf8_view_v3,.-trnm_worker_journal_ingress_snapshot_utf8_view_v3

.globl trnm_worker_journal_ingress_snapshot_utf8_context_v3
.type trnm_worker_journal_ingress_snapshot_utf8_context_v3,@function
trnm_worker_journal_ingress_snapshot_utf8_context_v3:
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
.size trnm_worker_journal_ingress_snapshot_utf8_context_v3,.-trnm_worker_journal_ingress_snapshot_utf8_context_v3

.globl trnm_worker_journal_ingress_snapshot_utf8_release_v3
.type trnm_worker_journal_ingress_snapshot_utf8_release_v3,@function
trnm_worker_journal_ingress_snapshot_utf8_release_v3:
 CHECK_UTF8_OWNER
 jmp wjt_reader_release
.size trnm_worker_journal_ingress_snapshot_utf8_release_v3,.-trnm_worker_journal_ingress_snapshot_utf8_release_v3

.section .wjt_read_rx,"ax",@progbits
.balign 4096
wjt_reader_image:
.incbin "reader-image.rx"
.section .wjt_read_rw,"aw",@progbits
.balign 4096
.incbin "reader-image.rw"
.section .note.GNU-stack,"",@progbits
