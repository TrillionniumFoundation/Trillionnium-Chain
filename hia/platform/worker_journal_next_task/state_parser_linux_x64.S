/* Public WorkerState borrowed-span ABI only. All JSON business semantics
 * execute in journal_state_parse.hepta through the actual selfhost object.
 * The public result remains 80 bytes; a private 512-byte HIA context lives
 * only for this call. The caller supplies disjoint scratch >= input length.
 */
.intel_syntax noprefix
.section .text
.p2align 4
.globl trnm_worker_state_parse_v1
.type trnm_worker_state_parse_v1,@function
trnm_worker_state_parse_v1:
 test rdx,rdx
 jz .Lwjn_parse_abi
 test rsi,rsi
 js .Lwjn_parse_abi
 mov r10,rdx
 add r10,80
 jc .Lwjn_parse_abi
 cmp r8,rsi
 jb .Lwjn_parse_abi
 test rsi,rsi
 jz .Lwjn_parse_admitted
 test rdi,rdi
 jz .Lwjn_parse_abi
 test rcx,rcx
 jz .Lwjn_parse_abi
 mov r9,rdi
 add r9,rsi
 jc .Lwjn_parse_abi
 mov r11,rcx
 add r11,rsi
 jc .Lwjn_parse_abi
 cmp rdi,r10
 jae .Lwjn_input_output_disjoint
 cmp rdx,r9
 jb .Lwjn_parse_abi
.Lwjn_input_output_disjoint:
 cmp rcx,r10
 jae .Lwjn_scratch_output_disjoint
 cmp rdx,r11
 jb .Lwjn_parse_abi
.Lwjn_scratch_output_disjoint:
 cmp rcx,r9
 jae .Lwjn_parse_admitted
 cmp rdi,r11
 jb .Lwjn_parse_abi

.Lwjn_parse_admitted:
 push rbx
 sub rsp,512
 mov rbx,rdx
 mov r9,r8
 mov r8,rcx
 mov rdx,rsp
 mov ecx,512
 call trnm_worker_state_hia_v1
 mov r10,rax
 shr r10,32
 jnz .Lwjn_parser_private_abi
 cmp eax,100
 jae .Lwjn_parser_private_abi
 mov rdi,rbx
 mov rsi,rsp
 mov ecx,10
 cld
 rep movsq
 test eax,eax
 jz .Lwjn_parser_return
 mov r10d,9
 shl r10,32
 or rax,r10
 jmp .Lwjn_parser_return
.Lwjn_parser_private_abi:
 movabs rax,0x400000000
.Lwjn_parser_return:
 add rsp,512
 pop rbx
 ret
.Lwjn_parse_abi:
 movabs rax,0x400000000
 ret
.size trnm_worker_state_parse_v1,.-trnm_worker_state_parse_v1
.section .note.GNU-stack,"",@progbits
