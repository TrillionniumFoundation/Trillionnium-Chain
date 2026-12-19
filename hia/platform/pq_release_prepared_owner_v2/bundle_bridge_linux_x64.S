/* Authored SysV x86-64 same-call bundle owner bridge.
 * HIA emits the linked object; this assembly is the independent reference.
 * Frozen behavior: prepared_owner_v1/bundle_bridge.c. No C code is compiled.
 */
.intel_syntax noprefix
.text
.set R_BYTES,131136
.set A_BYTES,164352
.set STATE_FIXED,334
.set HISTORY_ROW,33
.set HISTORY_MAX,4096
.set SIG_BYTES,3309
.set SIG_ROW,4130
.set KEY_BYTES,1974
.set KEY_ROW,2006
.set QUORUM_HEAD,232
.set NATIVE_WORK,32896
.set RESULT_BYTES,248
.set W_BUNDLE,0
.set W_IDENTITY,168
.set W_DIGEST,201
.set W_PROPOSAL,233
.set W_ROOT_DIGEST,297
.set W_METADATA,329
.set W_MESSAGE,505
.set W_MESSAGE_AGAIN,689
.set W_RESULT,873
.set W_BINDING,1121
.set W_STORAGE,1322
.set B_FRAME,408
.hidden trnm_bundle_v1_unsigned
.hidden trnm_bundle_v1_identity
.hidden trnm_bundle_v1_locator
.hidden trnm_bundle_v1_message
.hidden trnm_bundle_v1_state
.hidden trnm_bundle_v1_guard
.hidden trnm_prepared_callback_verify
/* Six saved registers; each frame size is 8 mod16. */
.macro ENTER amount
 push rbx
 push rbp
 push r12
 push r13
 push r14
 push r15
 sub rsp,\amount
 mov r12,rsp
.endm
.macro LEAVE amount
 add rsp,\amount
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbp
 pop rbx
 ret
.endm
.macro COPY dst,src,amount
 lea rdi,\dst
 lea rsi,\src
 mov ecx,\amount
 cld
 rep movsb
.endm
.type .Lb2_disjoint,@function
.Lb2_disjoint:
 mov r8,rdi
 add r8,rsi
 jc .Lb2_disjoint_no
 mov r9,rdx
 add r9,rcx
 jc .Lb2_disjoint_no
 cmp r8,rdx
 jbe .Lb2_disjoint_yes
 cmp r9,rdi
 ja .Lb2_disjoint_no
.Lb2_disjoint_yes:
 mov eax,1
 ret
.Lb2_disjoint_no:
 xor eax,eax
 ret
.size .Lb2_disjoint,.-.Lb2_disjoint
/* Division bounds every row multiplication before offset advancement. */
.type .Lb2_decode_frame,@function
.Lb2_decode_frame:
 cmp rsi,1427
 jb .Lb2_decode_no
 movabs rax,0x31304c4c55464252
 cmp [rdi+1067],rax
 jne .Lb2_decode_no
 mov r10,rdx
 mov rax,[rdi+1075]
 mov [r10],rax
 mov rax,[rdi+1083]
 mov [r10+8],rax
 mov rax,[rdi+1091]
 mov [r10+16],rax
 mov rax,[rdi+1099]
 mov [r10+24],rax
 mov r8d,1107
 mov rax,rsi
 sub rax,r8
 jc .Lb2_decode_no
 xor edx,edx
 mov ecx,877
 div rcx
 mov r9,[r10]
 cmp r9,rax
 ja .Lb2_decode_no
 imul r9,r9,877
 add r8,r9
 mov rax,rsi
 sub rax,r8
 jc .Lb2_decode_no
 xor edx,edx
 mov ecx,1351
 div rcx
 mov r9,[r10+8]
 cmp r9,rax
 ja .Lb2_decode_no
 imul r9,r9,1351
 add r8,r9
 mov rax,rsi
 sub rax,r8
 jc .Lb2_decode_no
 xor edx,edx
 mov ecx,772
 div rcx
 mov r9,[r10+16]
 cmp r9,rax
 ja .Lb2_decode_no
 imul r9,r9,772
 add r8,r9
 mov [r10+32],r8
 mov rax,rsi
 sub rax,r8
 jc .Lb2_decode_no
 cmp rax,320
 jb .Lb2_decode_no
 add r8,320
 mov rax,rsi
 sub rax,r8
 jc .Lb2_decode_no
 xor edx,edx
 mov ecx,578
 div rcx
 mov r9,[r10+24]
 cmp r9,rax
 ja .Lb2_decode_no
 imul r9,r9,578
 add r8,r9
 xor eax,eax
 cmp r8,rsi
 sete al
 ret
.Lb2_decode_no:
 xor eax,eax
 ret
.size .Lb2_decode_frame,.-.Lb2_decode_frame
/* Exact original state projection; retain append-only physical history. */
.type .Lb2_state_projection,@function
.Lb2_state_projection:
 ENTER 8
 mov rbx,rdi
 mov rbp,rsi
 mov r13,rdx
 mov r14,rcx
 mov r15,r8
 mov al,[r13+32]
 mov [rbx],al
 COPY [rbx+1],[r13],32
 COPY [rbx+33],[r13+40],24
 COPY [rbx+57],[r13+64],32
 mov al,[r13+96]
 mov [rbx+89],al
 COPY [rbx+90],[r13+104],32
 COPY [rbx+122],[r13+136],32
 mov al,[r13+168]
 mov [rbx+154],al
 COPY [rbx+155],[rbp+80],32
 COPY [rbx+187],[rbp+160],32
 COPY [rbx+219],[rbp+144],8
 COPY [rbx+227],[rbp+152],8
 COPY [rbx+235],[rbp+80],32
 mov al,[rbp+256]
 mov [rbx+267],al
 COPY [rbx+268],[rbp+280],32
 COPY [rbx+300],[rbp+192],8
 COPY [rbx+308],[rbp+56],8
 mov [rbx+316],r14
 COPY [rbx+324],[rbp+64],8
 mov [rbx+332],r15w
 xor r9d,r9d
.Lb2_state_history:
 cmp r9,r15
 jae .Lb2_state_done
 imul r10,r9,40
 lea r10,[rbp+512+r10]
 imul r11,r9,HISTORY_ROW
 lea r11,[rbx+STATE_FIXED+r11]
 mov al,[r10]
 mov [r11],al
 COPY [r11+1],[r10+8],32
 inc r9
 jmp .Lb2_state_history
.Lb2_state_done:
 LEAVE 8
.size .Lb2_state_projection,.-.Lb2_state_projection
.type .Lb2_state_error,@function
.Lb2_state_error:
 test rdi,rdi
 jz .Lb2_state_error_zero
 cmp rdi,201
 je .Lb2_state_error_18
 cmp rdi,202
 je .Lb2_state_error_9
 cmp rdi,203
 je .Lb2_state_error_10
 cmp rdi,204
 je .Lb2_state_error_11
 cmp rdi,205
 je .Lb2_state_error_12
 cmp rdi,206
 je .Lb2_state_error_14
 cmp rdi,207
 je .Lb2_state_error_15
 cmp rdi,208
 je .Lb2_state_error_16
 mov eax,105
 ret
.Lb2_state_error_zero:
 xor eax,eax
 ret
.Lb2_state_error_18:
 mov eax,18
 ret
.Lb2_state_error_9:
 mov eax,9
 ret
.Lb2_state_error_10:
 mov eax,10
 ret
.Lb2_state_error_11:
 mov eax,11
 ret
.Lb2_state_error_12:
 mov eax,12
 ret
.Lb2_state_error_14:
 mov eax,14
 ret
.Lb2_state_error_15:
 mov eax,15
 ret
.Lb2_state_error_16:
 mov eax,16
 ret
.size .Lb2_state_error,.-.Lb2_state_error
/* packed is argument seven, at entry RSP+8 (frame base+112). */
.type .Lb2_consume_projection,@function
.Lb2_consume_projection:
 ENTER 56
 mov rbx,rdi
 mov rbp,rsi
 mov r13,rdx
 mov r14,rcx
 mov r15,r8
 mov [r12],r9
 mov rax,[r12+112]
 mov [r12+8],rax
 mov byte ptr [rbx],3
 mov [rbx+1],r9
 COPY [rbx+9],[rbp+W_ROOT_DIGEST],32
 COPY [rbx+41],[r13+112],32
 COPY [rbx+73],[rbp+W_MESSAGE],184
 COPY [rbx+257],[rbp+W_MESSAGE_AGAIN],184
 COPY [rbx+441],[rbp+W_METADATA+32],8
 COPY [rbx+449],[r14+32],8
 mov qword ptr [r12+16],0
.Lb2_consume_loop:
 mov rax,[r12+16]
 cmp rax,[r12]
 jae .Lb2_consume_done
 imul r8,rax,SIG_ROW
 add r8,[r12+8]
 add r8,2
 imul r9,rax,6698
 lea r9,[rbx+457+r9]
 imul r10,rax,48
 add r10,r15
 COPY [r9],[r8],32
 mov qword ptr [r9+32],SIG_BYTES
 COPY [r9+40],[r8+34],SIG_BYTES
 COPY [r9+3349],[r10],32
 mov rax,[r10+40]
 mov [r9+3381],rax
 mov r11,[r10+32]
 COPY [r9+3389],[r11],SIG_BYTES
 inc qword ptr [r12+16]
 jmp .Lb2_consume_loop
.Lb2_consume_done:
 LEAVE 56
.size .Lb2_consume_projection,.-.Lb2_consume_projection
/* No allocation, native call or fallible decision remains at publication. */
.type .Lb2_publish,@function
.Lb2_publish:
 ENTER 8
 mov rbx,rdi
 mov rbp,rsi
 mov r13,rdx
 mov r14,rcx
 mov r15,r8
 mov [r12],r9
 COPY [rbx+192],[rbp+48],8
 mov qword ptr [rbx+256],1
 COPY [rbx+264],[rbp+40],8
 COPY [rbx+272],[rbp+56],8
 COPY [rbx+280],[rbp+136],32
 cmp byte ptr [r13+W_PROPOSAL+32],0
 jne .Lb2_publish_checkpoint
 imul r8,r15,40
 lea r8,[rbx+512+r8]
 mov qword ptr [r8],1
 COPY [r8+8],[rbp+136],32
 lea rax,[r15+1]
 mov [rbx+72],rax
.Lb2_publish_checkpoint:
 COPY [rbx+80],[r13+W_PROPOSAL],32
 mov [rbx+56],r14
 add qword ptr [rbx+64],1
 mov rdi,[r12]
 lea rsi,[r13+W_RESULT]
 mov ecx,RESULT_BYTES
 cld
 rep movsb
 LEAVE 8
.size .Lb2_publish,.-.Lb2_publish

/* Same public ABI and original signed domains; separate owner DSO.
 * Frame0..64: nine input arguments;72:a;80:m;88:initial;96:root;104:role offset;
 *112:role;120:keys;128:history;136:largest;144:scratch size;152:packed count;
 *160:state size;168:packed size;176:quorum size;184:consume size;192:fixed size;
 *200:w;208:scratch;216:state;224:packed;232:quorum;240:consume;248:result;
 *256:index;264:key;272..311:frame;312..392:outer;393/394:unused bytes.
 */
.globl trnm_pq_bundle_accept_v1
.type trnm_pq_bundle_accept_v1,@function
trnm_pq_bundle_accept_v1:
 ENTER B_FRAME
 mov [r12],rdi
 mov [r12+8],rsi
 mov [r12+16],rdx
 mov [r12+24],rcx
 mov [r12+32],r8
 mov [r12+40],r9
 mov rax,[r12+B_FRAME+56]
 mov [r12+48],rax
 mov rax,[r12+B_FRAME+64]
 mov [r12+56],rax
 mov rax,[r12+B_FRAME+72]
 mov [r12+64],rax
 cmp qword ptr [r12+40],0
 je .Lb2_input
 cmp qword ptr [r12+56],0
 je .Lb2_input
 cmp qword ptr [r12+48],0
 js .Lb2_input
 cmp qword ptr [r12+64],RESULT_BYTES
 jb .Lb2_input
 call trnm_pq_rotation_kind@PLT
 cmp rax,1
 jne .Lb2_input
 mov rdi,[r12+8]
 call trnm_pq_transition_kind@PLT
 cmp rax,2
 jne .Lb2_input
 mov rax,[r12]
 mov rdi,[rax+32]
 mov [r12+72],rdi
 call trnm_pq_transition_kind@PLT
 cmp rax,1
 jne .Lb2_abi
 mov rax,[r12+8]
 add rax,64
 mov [r12+80],rax
 mov rdi,[r12+56]
 mov esi,RESULT_BYTES
 mov rdx,[r12+40]
 mov rcx,[r12+48]
 call .Lb2_disjoint
 test eax,eax
 jz .Lb2_input
 mov rdi,[r12+56]
 mov esi,RESULT_BYTES
 mov rdx,[r12]
 mov ecx,R_BYTES
 call .Lb2_disjoint
 test eax,eax
 jz .Lb2_input
 mov rdi,[r12+56]
 mov esi,RESULT_BYTES
 mov rdx,[r12+72]
 mov ecx,A_BYTES
 call .Lb2_disjoint
 test eax,eax
 jz .Lb2_input
 mov rdi,[r12+56]
 mov esi,RESULT_BYTES
 mov rdx,[r12+8]
 mov ecx,240
 call .Lb2_disjoint
 test eax,eax
 jz .Lb2_input
 mov rdi,[r12+40]
 mov rsi,[r12+48]
 lea rdx,[r12+272]
 call .Lb2_decode_frame
 test eax,eax
 jz .Lb2_input
 mov rbp,[r12+72]
 mov r13,[r12+80]
 mov r15,[r12+40]
 mov rax,[rbp+32]
 mov [r12+88],rax
 mov rax,[rax+32]
 mov [r12+96],rax
 mov rax,[rax+72]
 mov [r12+104],rax
 lea rdi,[r12+312]
 mov ecx,83
 xor eax,eax
 cld
 rep stosb
 COPY [r12+313],[r13+32],8
 COPY [r12+321],[r13+136],32
 mov rax,[r12+304]
 lea r8,[r15+288+rax]
 COPY [r12+353],[r8],32
 mov rax,[r12+104]
 mov [r12+385],rax
 lea rdi,[r12+312]
 mov esi,81
 lea rdx,[r12+393]
 xor ecx,ecx
 lea r8,[r12+394]
 xor r9d,r9d
 call trnm_bundle_v1_guard
 test rax,rax
 jnz .Lb2_return
 mov rax,[r12+96]
 add rax,[r12+104]
 add rax,256
 mov [r12+112],rax
 mov rdx,[rax+2]
 mov [r12+120],rdx
 test rdx,rdx
 jz .Lb2_abi
 cmp rdx,16
 ja .Lb2_abi
 mov rdx,[rbp+72]
 mov [r12+128],rdx
 cmp rdx,HISTORY_MAX
 ja .Lb2_abi
 mov rax,[r12+272]
 cmp rax,[r12+280]
 cmovb rax,[r12+280]
 cmp rax,[r12+296]
 cmovb rax,[r12+296]
 mov [r12+136],rax
 movabs rdx,384307168202282257
 cmp rax,rdx
 ja .Lb2_input
 imul rax,rax,48
 add rax,3232
 mov edx,NATIVE_WORK
 cmp rax,rdx
 cmovb rax,rdx
 mov [r12+144],rax
 mov rcx,[r12+24]
 xor eax,eax
 cmp rcx,16
 cmovbe rax,rcx
 mov [r12+152],rax
 imul rdx,qword ptr [r12+128],HISTORY_ROW
 add rdx,STATE_FIXED
 mov [r12+160],rdx
 imul rcx,rax,SIG_ROW
 add rcx,2
 mov [r12+168],rcx
 imul r8,qword ptr [r12+120],KEY_ROW
 imul r9,rax,SIG_ROW
 lea r8,[r8+r9+QUORUM_HEAD]
 mov [r12+176],r8
 imul r9,rax,6698
 add r9,457
 mov [r12+184],r9
 lea rax,[rdx+rcx+W_STORAGE]
 add rax,r8
 add rax,r9
 mov [r12+192],rax
 mov rdx,-1
 sub rdx,rax
 cmp [r12+144],rdx
 ja .Lb2_allocation
 mov rsi,rax
 add rsi,[r12+144]
 mov edi,1
 call calloc@PLT
 test rax,rax
 jz .Lb2_allocation
 mov [r12+200],rax
 mov rbx,rax
 lea r14,[rbx+W_STORAGE]
 mov [r12+208],r14
 mov rax,r14
 add rax,[r12+144]
 mov [r12+216],rax
 add rax,[r12+160]
 mov [r12+224],rax
 add rax,[r12+168]
 mov [r12+232],rax
 add rax,[r12+176]
 mov [r12+240],rax
 mov qword ptr [r12+248],105
 mov rdi,r15
 mov rsi,[r12+48]
 lea rdx,[rbx+W_BUNDLE]
 mov ecx,168
 mov r8,r14
 mov r9,[r12+144]
 call trnm_bundle_v1_unsigned
 test rax,rax
 jz .Lb2_identity
 cmp rax,100
 je .Lb2_done_input
 cmp rax,102
 je .Lb2_done
 cmp rax,103
 je .Lb2_done
 mov rdx,rax
 shr rdx,32
 jnz .Lb2_done
 mov qword ptr [r12+248],24
 jmp .Lb2_done
.Lb2_identity:
 COPY [rbx+W_IDENTITY],[rbp+160],32
 mov byte ptr [rbx+W_IDENTITY+32],1
 lea rdi,[rbx+W_IDENTITY]
 mov esi,33
 lea rdx,[rbx+W_DIGEST]
 mov ecx,32
 mov r8,r14
 mov r9,[r12+144]
 call trnm_bundle_v1_identity
 test rax,rax
 jnz .Lb2_done
 mov byte ptr [rbx+W_BINDING],1
 COPY [rbx+W_BINDING+1],[rbx+W_DIGEST],32
 COPY [rbx+W_BINDING+33],[r15+42],32
 mov rax,[r12+24]
 mov [rbx+W_BINDING+65],rax
 cmp qword ptr [r12+152],0
 je .Lb2_signature_sizes
 cmp qword ptr [r12+16],0
 je .Lb2_done_input
 mov rdi,[r12+56]
 mov esi,RESULT_BYTES
 mov rdx,[r12+16]
 imul rcx,qword ptr [r12+152],48
 call .Lb2_disjoint
 test eax,eax
 jz .Lb2_done_input
.Lb2_signature_sizes:
 xor ecx,ecx
 mov rdx,[r12+16]
.Lb2_signature_sizes_loop:
 cmp rcx,[r12+152]
 jae .Lb2_binding_guard
 imul rax,rcx,48
 mov rax,[rdx+40+rax]
 mov [rbx+W_BINDING+73+rcx*8],rax
 inc rcx
 jmp .Lb2_signature_sizes_loop
.Lb2_binding_guard:
 lea rdi,[rbx+W_BINDING]
 mov esi,201
 lea rdx,[rbx+W_DIGEST]
 xor ecx,ecx
 mov r8,r14
 mov r9,[r12+144]
 call trnm_bundle_v1_guard
 mov [r12+248],rax
 test rax,rax
 jnz .Lb2_done
 mov qword ptr [r12+248],105
 mov rdx,[r12+224]
 mov rax,[r12+24]
 mov [rdx],ax
 mov qword ptr [r12+256],0
.Lb2_pack_loop:
 mov rax,[r12+256]
 cmp rax,[r12+152]
 jae .Lb2_locator
 imul r8,rax,48
 add r8,[r12+16]
 mov rdx,[r8+32]
 test rdx,rdx
 jz .Lb2_done_input
 mov rdi,[r12+56]
 mov esi,RESULT_BYTES
 mov ecx,SIG_BYTES
 call .Lb2_disjoint
 test eax,eax
 jz .Lb2_done_input
 imul r8,qword ptr [r12+256],48
 add r8,[r12+16]
 imul r9,qword ptr [r12+256],SIG_ROW
 add r9,[r12+224]
 add r9,2
 COPY [r9],[r8],32
 mov word ptr [r9+32],SIG_BYTES
 mov r10,[r8+32]
 COPY [r9+34],[r10],SIG_BYTES
 inc qword ptr [r12+256]
 jmp .Lb2_pack_loop

.Lb2_locator:
 mov rdi,[r12+224]
 mov rsi,[r12+168]
 lea rdx,[rbx+W_DIGEST]
 mov ecx,32
 mov r8,r14
 mov r9,[r12+144]
 call trnm_bundle_v1_locator
 test rax,rax
 jnz .Lb2_done_signature
 mov byte ptr [rbx+W_BINDING],2
 COPY [rbx+W_BINDING+1],[rbx+W_DIGEST],32
 COPY [rbx+W_BINDING+33],[r15+74],32
 lea rdi,[rbx+W_BINDING]
 mov esi,65
 lea rdx,[rbx+W_DIGEST]
 xor ecx,ecx
 mov r8,r14
 mov r9,[r12+144]
 call trnm_bundle_v1_guard
 mov [r12+248],rax
 test rax,rax
 jnz .Lb2_done
 mov qword ptr [r12+248],105
 COPY [rbx+W_ROOT_DIGEST],[rbp+112],32
 COPY [rbx+W_METADATA],[r13],176
 mov rdi,[r12+216]
 mov rsi,rbp
 mov rdx,r13
 mov rcx,[r12+32]
 mov r8,[r12+128]
 call .Lb2_state_projection
 mov rdi,[r12+216]
 mov esi,155
 lea rdx,[rbx+W_MESSAGE]
 mov ecx,184
 mov r8,r14
 mov r9,[r12+144]
 call trnm_bundle_v1_message
 test rax,rax
 jnz .Lb2_done
 mov r10,[r12+232]
 mov rax,[r12+120]
 mov [r10],ax
 mov rax,[r12+24]
 mov [r10+2],ax
 mov r11,[r12+112]
 COPY [r10+4],[r11],2
 mov byte ptr [r10+6],1
 COPY [r10+8],[rbp+160],32
 COPY [r10+40],[rbp+144],8
 COPY [r10+48],[rbx+W_MESSAGE],184
 mov rax,[r12+112]
 add rax,10
 mov [r12+264],rax
 mov qword ptr [r12+256],0
.Lb2_key_loop:
 mov rax,[r12+256]
 cmp rax,[r12+120]
 jae .Lb2_quorum_signatures
 mov r8,[r12+264]
 cmp qword ptr [r8+32],KEY_BYTES
 jne .Lb2_done
 imul r9,rax,KEY_ROW
 add r9,[r12+232]
 add r9,QUORUM_HEAD
 COPY [r9],[r8],32
 COPY [r9+32],[r8+40],KEY_BYTES
 add qword ptr [r12+264],2014
 inc qword ptr [r12+256]
 jmp .Lb2_key_loop
.Lb2_quorum_signatures:
 imul rdi,qword ptr [r12+120],KEY_ROW
 add rdi,[r12+232]
 add rdi,QUORUM_HEAD
 mov rsi,[r12+224]
 add rsi,2
 mov rcx,[r12+168]
 sub rcx,2
 cld
 rep movsb
 mov rax,[r12+88]
 mov rdi,[rax+40]
 mov rsi,[r12+232]
 mov rdx,[r12+176]
 mov rcx,r14
 mov r8,[r12+144]
 call trnm_prepared_callback_verify
 test rax,rax
 jnz .Lb2_done_signature
 mov rdi,[r12+216]
 mov rsi,[r12+160]
 lea rdx,[rbx+W_PROPOSAL]
 mov ecx,64
 mov r8,r14
 mov r9,[r12+144]
 call trnm_bundle_v1_state
 mov rdi,rax
 call .Lb2_state_error
 mov [r12+248],rax
 test rax,rax
 jnz .Lb2_done
 mov rdi,[r12+216]
 mov rsi,rbp
 mov rdx,r13
 mov rcx,[r12+32]
 mov r8,[r12+128]
 call .Lb2_state_projection
 mov rdi,[r12+216]
 mov esi,155
 lea rdx,[rbx+W_MESSAGE_AGAIN]
 mov ecx,184
 mov r8,r14
 mov r9,[r12+144]
 call trnm_bundle_v1_message
 test rax,rax
 jnz .Lb2_done_abi
 sub rsp,16
 mov rax,[r12+224]
 mov [rsp],rax
 mov rdi,[r12+240]
 mov rsi,rbx
 mov rdx,rbp
 mov rcx,r13
 mov r8,[r12+16]
 mov r9,[r12+152]
 call .Lb2_consume_projection
 add rsp,16
 mov rdi,[r12+240]
 mov rsi,[r12+184]
 lea rdx,[rbx+W_DIGEST]
 xor ecx,ecx
 mov r8,r14
 mov r9,[r12+144]
 call trnm_bundle_v1_guard
 mov [r12+248],rax
 test rax,rax
 jnz .Lb2_done
 cmp byte ptr [rbx+W_PROPOSAL+32],1
 ja .Lb2_done_abi
 COPY [rbx+W_RESULT],[rbx+W_BUNDLE],168
 mov qword ptr [rbx+W_RESULT+168],1
 COPY [rbx+W_RESULT+176],[r13+48],8
 COPY [rbx+W_RESULT+184],[r13+136],32
 COPY [rbx+W_RESULT+216],[rbx+W_PROPOSAL],32
 mov rdi,rbp
 mov rsi,r13
 mov rdx,rbx
 mov rcx,[r12+32]
 mov r8,[r12+128]
 mov r9,[r12+56]
 call .Lb2_publish
 jmp .Lb2_done
.Lb2_done_input:
 mov qword ptr [r12+248],104
 jmp .Lb2_done
.Lb2_done_signature:
 mov qword ptr [r12+248],24
 jmp .Lb2_done
.Lb2_done_abi:
 mov qword ptr [r12+248],105
.Lb2_done:
 mov rdi,rbx
 call free@PLT
 mov rax,[r12+248]
 jmp .Lb2_return
.Lb2_input:
 mov eax,104
 jmp .Lb2_return
.Lb2_abi:
 mov eax,105
 jmp .Lb2_return
.Lb2_allocation:
 mov eax,103
.Lb2_return:
 LEAVE B_FRAME
.size trnm_pq_bundle_accept_v1,.-trnm_pq_bundle_accept_v1
.section .note.GNU-stack,"",@progbits
