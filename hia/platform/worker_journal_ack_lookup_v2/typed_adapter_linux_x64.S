/* Complete closed typed journal read owner.
 * The unchanged reader completes admission before genuine HIA planning and
 * AckRecord/MessageIngressRecord decoding. ISA owns platform allocation only.
 */
.intel_syntax noprefix
.text
.include "reader_offsets.inc"
.set ABITAG,0x400000000
.set ALLOCTAG,0x500000000
.set JSONTAG,0x900000000
.set BLOBMAGIC,0x0031304452544a57
.set ERRORMAGIC,0x0032524552544a57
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

.globl wjlk2_typed_read_ack_v2
.type wjlk2_typed_read_ack_v2,@function
wjlk2_typed_read_ack_v2:
 test r8,r8
 jz wjlk2_bad_argument
 mov r9,r8
 mov r8d,1
 jmp wjlk2_read
.size wjlk2_typed_read_ack_v2,.-wjlk2_typed_read_ack_v2

.globl wjlk2_typed_read_ingress_v2
.type wjlk2_typed_read_ingress_v2,@function
wjlk2_typed_read_ingress_v2:
 test r8,r8
 jz wjlk2_bad_argument
 mov r9,r8
 mov r8d,2
 jmp wjlk2_read
.size wjlk2_typed_read_ingress_v2,.-wjlk2_typed_read_ingress_v2

/* Locals are private; no unpublished owner ever escapes. Every selected HIA
 * f0 has the six-scalar readbuf/mutbuf/mutbuf ABI, with exact object provenance.
 */
wjlk2_read:
 test rdx,rdx
 jz wjlk2_bad_argument
 test rcx,rcx
 jz wjlk2_bad_argument
 test rsi,rsi
 js wjlk2_bad_argument
 test rdi,rdi
 jnz wjlk2_read_admitted
 test rsi,rsi
 jnz wjlk2_bad_argument
wjlk2_read_admitted:
 push rbp
 mov rbp,rsp
 sub rsp,640
 mov [rbp-8],rbx
 mov [rbp-16],r12
 mov [rbp-24],r13
 mov [rbp-32],r14
 mov [rbp-40],r15
 mov [rbp-48],rdx
 mov [rbp-56],rcx
 mov [rbp-64],r8
 mov [rbp-280],r9
 mov qword ptr [r9],0
 mov qword ptr [rbp-288],0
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
 je wjlk2_decoder_magic
 movabs rax,INGRESMAGIC
wjlk2_decoder_magic:
 mov [rbp-232],rax
 mov rdi,[rbp-216]
 mov rsi,[rbp-224]
 lea rdx,[rbp-72]
 mov rcx,[rbp-56]
 add rcx,48
 call wjlk2_reader_read_raw
 test rax,rax
 jnz wjlk2_reader_failure
 mov rdi,[rbp-72]
 lea rsi,[rbp-448]
 call wjlk2_reader_snapshot
 test rax,rax
 jnz wjlk2_component_failure
 mov rdi,[rbp-72]
 lea rsi,[rbp-80]
 lea rdx,[rbp-88]
 call wjlk2_reader_view
 test rax,rax
 jnz wjlk2_component_failure
 mov rax,[rbp-416]
 cmp rax,100000
 ja wjlk2_component_failure
 mov [rbp-160],rax
 imul rax,rax,24
 add rax,64
 mov [rbp-104],rax
 mov rdi,rax
 call wjlk2_allocate
 cmp rax,-4095
 jae wjlk2_allocation_failure
 mov [rbp-96],rax
 mov rdi,[rbp-80]
 mov rsi,[rbp-88]
 mov rdx,rax
 mov rcx,[rbp-104]
 lea r8,[rbp-512]
 mov r9d,64
 call wjlk2_plan
 test rax,rax
 jnz wjlk2_component_failure
 mov rbx,[rbp-96]
 movabs rax,0x3153454e494c4a57
 cmp [rbx],rax
 jne wjlk2_component_failure
 mov rax,[rbp-160]
 cmp [rbx+8],rax
 jne wjlk2_component_failure
 mov rax,[rbp-88]
 cmp [rbx+24],rax
 jne wjlk2_component_failure
 mov rax,[rbp-104]
 cmp [rbx+40],rax
 jne wjlk2_component_failure
 mov rax,[rbx+16]
 cmp rax,[rbp-88]
 ja wjlk2_component_failure
 mov [rbp-168],rax
 add rax,2048
 mov [rbp-208],rax
 mov rax,[rbx+32]
 mov [rbp-176],rax
 cmp qword ptr [rbp-160],0
 je wjlk2_owner_allocate
 mov rdi,[rbp-208]
 mov [rbp-120],rdi
 call wjlk2_allocate
 cmp rax,-4095
 jae wjlk2_allocation_failure
 mov [rbp-112],rax
 mov rdi,[rbp-208]
 mov [rbp-136],rdi
 call wjlk2_allocate
 cmp rax,-4095
 jae wjlk2_allocation_failure
 mov [rbp-128],rax
wjlk2_owner_allocate:
 mov rax,[rbp-160]
 imul rax,rax,40
 add rax,160
 mov [rbp-192],rax
 mov rdx,[rbp-160]
 test rdx,rdx
 jz wjlk2_owner_round
 imul rdx,rdx,2055
 add rax,rdx
 jc wjlk2_component_failure
 add rax,[rbp-88]
 jc wjlk2_component_failure
wjlk2_owner_round:
 add rax,4095
 jc wjlk2_component_failure
 and rax,-4096
 mov [rbp-152],rax
 mov rdi,rax
 call wjlk2_allocate
 cmp rax,-4095
 jae wjlk2_allocation_failure
 mov [rbp-144],rax
 mov qword ptr [rbp-184],0
wjlk2_next_record:
 mov rax,[rbp-184]
 cmp rax,[rbp-160]
 je wjlk2_all_records_decoded
 imul rax,rax,24
 mov rbx,[rbp-96]
 lea rbx,[rbx+rax+64]
 mov rax,[rbx]
 mov [rbp-240],rax
 mov rdx,[rbx+8]
 mov [rbp-248],rdx
 add rax,rdx
 jc wjlk2_component_failure
 cmp rax,[rbp-88]
 ja wjlk2_component_failure
 cmp rdx,[rbp-168]
 ja wjlk2_component_failure
 mov rax,[rbx+16]
 test rax,rax
 jz wjlk2_component_failure
 cmp rax,[rbp-176]
 ja wjlk2_component_failure
 mov [rbp-256],rax
 mov rdi,[rbp-80]
 add rdi,[rbp-240]
 mov rsi,[rbp-248]
 mov rdx,[rbp-128]
 mov rcx,[rbp-208]
 mov r8,[rbp-112]
 mov r9,[rbp-208]
 cmp qword ptr [rbp-64],1
 jne wjlk2_call_ingress
 call wjlk2_ack
 jmp wjlk2_decoded
wjlk2_call_ingress:
 call wjlk2_ingress
wjlk2_decoded:
 mov rdx,rax
 shr rdx,32
 test rdx,rdx
 jnz wjlk2_component_failure
 cmp eax,100
 je wjlk2_component_failure
 mov [rbp-264],rax
 mov rbx,[rbp-128]
 cmp [rbx+40],rax
 jne wjlk2_component_failure
 mov rax,[rbp-232]
 cmp [rbx],rax
 jne wjlk2_component_failure
 mov rax,[rbx+8]
 cmp rax,256
 jb wjlk2_component_failure
 cmp rax,[rbp-208]
 ja wjlk2_component_failure
 mov rdx,[rbp-248]
 add rdx,2048
 cmp rax,rdx
 ja wjlk2_component_failure
 cmp qword ptr [rbp-264],0
 jne wjlk2_typed_failure
 mov [rbp-272],rax
 mov rdx,[rbp-192]
 add rdx,7
 and rdx,-8
 mov rcx,rdx
 add rcx,rax
 jc wjlk2_component_failure
 cmp rcx,[rbp-152]
 ja wjlk2_component_failure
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
 jmp wjlk2_next_record

/* The raw reader owner still exists here. Future snapshot hashing must be
 * composed after this label, never before the last successful typed decode.
 */
wjlk2_all_records_decoded:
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
 jmp wjlk2_cleanup

wjlk2_reader_failure:
 mov [rbp-200],rax
 mov rdx,[rbp-56]
 mov qword ptr [rdx+16],1
 movabs rdx,0x600000000
 cmp rax,rdx
 jne wjlk2_cleanup
 /* The unchanged v3 reader has already released the actual File. */
 cmp qword ptr [rbp-72],0
 je wjlk2_component_failure
 mov qword ptr [rbp-288],1
 jmp wjlk2_cleanup
wjlk2_typed_failure:
 cmp qword ptr [rbx+8],256
 jne wjlk2_component_failure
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
 movabs rax,JSONTAG
 or rax,[rbp-264]
 mov [rbp-200],rax
 mov qword ptr [rbp-288],2
 jmp wjlk2_cleanup
wjlk2_allocation_failure:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 jmp wjlk2_private_failure
wjlk2_component_failure:
 movabs rax,ABITAG+4
wjlk2_private_failure:
 mov [rbp-200],rax
 mov rdx,[rbp-56]
 mov qword ptr [rdx+16],3
wjlk2_cleanup:
 mov rdi,[rbp-96]
 test rdi,rdi
 jz wjlk2_cleanup_scratch
 mov rsi,[rbp-104]
 mov eax,11
 syscall
 test rax,rax
 jnz wjlk2_cleanup_abort
wjlk2_cleanup_scratch:
 mov rdi,[rbp-112]
 test rdi,rdi
 jz wjlk2_cleanup_output
 mov rsi,[rbp-120]
 mov eax,11
 syscall
 test rax,rax
 jnz wjlk2_cleanup_abort
wjlk2_cleanup_output:
 mov rdi,[rbp-128]
 test rdi,rdi
 jz wjlk2_cleanup_raw
 mov rsi,[rbp-136]
 mov eax,11
 syscall
 test rax,rax
 jnz wjlk2_cleanup_abort
wjlk2_cleanup_raw:
 mov rdi,[rbp-72]
 test rdi,rdi
 jz wjlk2_cleanup_complete
 cmp qword ptr [rbp-288],0
 jne wjlk2_cleanup_complete
 call wjlk2_reader_release
 test rax,rax
 jnz wjlk2_cleanup_abort
wjlk2_cleanup_complete:
 cmp qword ptr [rbp-200],0
 jne wjlk2_unpublish
 mov rdi,[rbp-144]
 mov rsi,[rbp-152]
 mov edx,1
 mov eax,10
 syscall
 cmp rax,-4095
 jae wjlk2_protection_failure
 mov rdx,[rbp-48]
 mov rax,[rbp-144]
 mov [rdx],rax
 jmp wjlk2_return
wjlk2_protection_failure:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 mov [rbp-200],rax
 mov rdx,[rbp-56]
 mov qword ptr [rdx+16],3
wjlk2_unpublish:
 mov rdi,[rbp-144]
 test rdi,rdi
 jz wjlk2_return
 mov rsi,[rbp-152]
 mov eax,11
 syscall
 test rax,rax
 jnz wjlk2_cleanup_abort
wjlk2_return:
 cmp qword ptr [rbp-288],0
 je wjlk2_return_status
 mov rdi,[rbp-72]
 mov rsi,[rbp-56]
 mov rdx,[rbp-200]
 mov rcx,[rbp-288]
 call wjlk2_seal_diagnostic
 test rax,rax
 jnz wjlk2_failed_seal
 mov rdx,[rbp-280]
 mov rax,[rbp-72]
 mov [rdx],rax
 jmp wjlk2_return_status
wjlk2_failed_seal:
 /* A seal failure is a distinct native/protocol result. The original error
  * cannot be published without its authentic immutable owner. */
 mov [rbp-200],rax
 mov rdx,[rbp-56]
 mov qword ptr [rdx+16],3
 mov rdi,[rbp-72]
 call wjlk2_reader_release
 test rax,rax
 jnz wjlk2_cleanup_abort
wjlk2_return_status:
 mov rax,[rbp-200]
 mov rbx,[rbp-8]
 mov r12,[rbp-16]
 mov r13,[rbp-24]
 mov r14,[rbp-32]
 mov r15,[rbp-40]
 leave
 ret
wjlk2_cleanup_abort:
 call abort@PLT
 ud2

/* Private native allocation, no caller-selected callbacks or code pointers. */
wjlk2_allocate:
 mov rsi,rdi
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 ret

.globl wjlk2_typed_read_view_v2
.type wjlk2_typed_read_view_v2,@function
wjlk2_typed_read_view_v2:
 test rsi,rsi
 jz wjlk2_bad_argument
 test rdx,rdx
 jz wjlk2_bad_argument
 test rdi,rdi
 jz wjlk2_bad_owner
 movabs rax,BLOBMAGIC
 cmp [rdi],rax
 jne wjlk2_bad_owner
 mov rax,[rdi+8]
 mov [rsi],rdi
 mov [rdx],rax
 xor eax,eax
 ret
.size wjlk2_typed_read_view_v2,.-wjlk2_typed_read_view_v2

.globl wjlk2_typed_read_snapshot_v2
.type wjlk2_typed_read_snapshot_v2,@function
wjlk2_typed_read_snapshot_v2:
 test rsi,rsi
 jz wjlk2_bad_argument
 test rdi,rdi
 jz wjlk2_bad_owner
 movabs rax,BLOBMAGIC
 cmp [rdi],rax
 jne wjlk2_bad_owner
 xchg rdi,rsi
 mov ecx,20
 cld
 rep movsq
 xor eax,eax
 ret
.size wjlk2_typed_read_snapshot_v2,.-wjlk2_typed_read_snapshot_v2

.globl wjlk2_typed_read_record_v2
.type wjlk2_typed_read_record_v2,@function
wjlk2_typed_read_record_v2:
 test rdx,rdx
 jz wjlk2_bad_argument
 test rdi,rdi
 jz wjlk2_bad_owner
 movabs rax,BLOBMAGIC
 cmp [rdi],rax
 jne wjlk2_bad_owner
 cmp rsi,[rdi+24]
 jae wjlk2_record_range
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
.size wjlk2_typed_read_record_v2,.-wjlk2_typed_read_record_v2

.globl wjlk2_typed_read_release_v2
.type wjlk2_typed_read_release_v2,@function
wjlk2_typed_read_release_v2:
 test rdi,rdi
 jz wjlk2_bad_owner
 movabs rax,BLOBMAGIC
 cmp [rdi],rax
 jne wjlk2_bad_owner
 mov rsi,[rdi+104]
 mov eax,11
 syscall
 cmp rax,-4095
 jae wjlk2_release_error
 xor eax,eax
 ret
wjlk2_release_error:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 ret
.size wjlk2_typed_read_release_v2,.-wjlk2_typed_read_release_v2
wjlk2_bad_argument:
 movabs rax,ABITAG+1
 ret
wjlk2_bad_owner:
 movabs rax,ABITAG+2
 ret
wjlk2_record_range:
 movabs rax,ABITAG+3
 ret

/* Only unused raw header[128..256) becomes the sealed failure context.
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
 jmp wjlk2_reader_release
.size trnm_worker_journal_ack_lookup_diagnostic_release_v2,.-trnm_worker_journal_ack_lookup_diagnostic_release_v2

wjlk2_diagnostic_bad_argument:
 movabs rax,ABITAG+1
 ret
wjlk2_diagnostic_bad_owner:
 movabs rax,ABITAG+2
 ret

.section .wjlk2_read_rx,"ax",@progbits
.balign 4096
wjlk2_reader_image:
.incbin "reader-image.rx"
.section .wjlk2_read_rw,"aw",@progbits
.balign 4096
.incbin "reader-image.rw"
.section .note.GNU-stack,"",@progbits
