/* WorkerState's SliceRead/Deserialize visitor, serde_json1.0.149
 * and serde/core/derive1.0.229. The diagnostic entry borrows a native span;
 * next_task_id separately admits at most4096. Caller supplies a disjoint scratch span at
 * least input.len bytes. Unknown values use the original iterative IgnoredAny
 * grammar, including its intentionally different string/number validation.
 * Internal registers r12=input,r13=len,r14=cursor,r15=scratch,rbp=context.
 */
.intel_syntax noprefix
.section .text
.set .LJ_OUT,0
.set .LJ_FOUND,16
.set .LJ_VALUE,24
.set .LJ_CODE,32
.set .LJ_POS,40
.set .LJ_KIND,56
.set .LJ_BITS,64
.set .LJ_BEGIN,72
.set .LJ_END,80
.set .LJ_POSITIVE,88
.set .LJ_SIGNIFICAND,96
.set .LJ_EXPONENT,104
.set .LJ_STRING_LEN,112
.set .LJ_DEPTH,120
.set .LJ_ENCLOSING,128
.set .LJ_EXP_POSITIVE,136
.set .LJ_STRING_MODE,144
.set .LJ_CONTAINER,152
.set .LJ_EXPECTED,160

.set .LJ_EOF_LIST,1
.set .LJ_EOF_OBJECT,2
.set .LJ_EOF_STRING,3
.set .LJ_EOF_VALUE,4
.set .LJ_COLON,5
.set .LJ_LIST_COMMA,6
.set .LJ_OBJECT_COMMA,7
.set .LJ_IDENTIFIER,8
.set .LJ_VALUE_START,9
.set .LJ_ESCAPE,10
.set .LJ_NUMBER,11
.set .LJ_NUMBER_RANGE,12
.set .LJ_UNICODE,13
.set .LJ_CONTROL,14
.set .LJ_KEY,15
.set .LJ_SURROGATE,16
.set .LJ_TRAILING_COMMA,17
.set .LJ_TRAILING,18
.set .LJ_HEX_END,19
.set .LJ_MISSING,40
.set .LJ_DUPLICATE,41
.set .LJ_LENGTH,42
.set .LJ_TYPE_STRUCT,43
.set .LJ_TYPE_U64,44
.set .LJ_VALUE_U64,45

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
 push rbp
 push rbx
 push r12
 push r13
 push r14
 push r15
 sub rsp,168
 mov r12,rdi
 mov r13,rsi
 mov r15,rcx
 mov rbx,rdx
 mov rbp,rsp
 mov rdi,rsp
 mov ecx,21
 xor eax,eax
 cld
 rep stosq
 mov [rbp+.LJ_OUT],rbx
 xor r14d,r14d
 call .Lwjn_json_ws
 cmp eax,-1
 je .Lwjn_top_eof
 cmp eax,123
 je .Lwjn_top_object
 cmp eax,91
 je .Lwjn_top_sequence
 mov edi,.LJ_TYPE_STRUCT
 call .Lwjn_invalid_type
 jmp .Lwjn_parse_finish
.Lwjn_top_eof:
 mov eax,.LJ_EOF_VALUE
 call .Lwjn_json_error_peek
 jmp .Lwjn_parse_finish

.Lwjn_top_sequence:
 inc r14
 call .Lwjn_json_ws
 cmp eax,-1
 je .Lwjn_sequence_eof
 cmp eax,93
 je .Lwjn_sequence_missing
 call .Lwjn_typed_u64
 test eax,eax
 jnz .Lwjn_parse_finish
 call .Lwjn_json_ws
 cmp eax,93
 je .Lwjn_sequence_done
 cmp eax,44
 je .Lwjn_sequence_comma
 cmp eax,-1
 je .Lwjn_sequence_eof
 mov eax,.LJ_TRAILING
 call .Lwjn_json_error_peek
 jmp .Lwjn_parse_finish
.Lwjn_sequence_comma:
 inc r14
 call .Lwjn_json_ws
 cmp eax,93
 mov eax,.LJ_TRAILING
 jne .Lwjn_sequence_comma_error
 mov eax,.LJ_TRAILING_COMMA
.Lwjn_sequence_comma_error:
 call .Lwjn_json_error_peek
 jmp .Lwjn_parse_finish
.Lwjn_sequence_eof:
 mov eax,.LJ_EOF_LIST
 call .Lwjn_json_error_peek
 jmp .Lwjn_parse_finish
.Lwjn_sequence_missing:
 inc r14
 mov eax,.LJ_LENGTH
 call .Lwjn_json_error_current
 jmp .Lwjn_parse_finish
.Lwjn_sequence_done:
 inc r14
 jmp .Lwjn_top_end

.Lwjn_top_object:
 inc r14
 call .Lwjn_json_ws
 cmp eax,125
 je .Lwjn_object_end
 cmp eax,-1
 je .Lwjn_object_eof
 cmp eax,34
 jne .Lwjn_object_bad_key
.Lwjn_object_key:
 inc r14
 mov edi,1
 call .Lwjn_json_string
 test eax,eax
 jnz .Lwjn_parse_finish
 cmp qword ptr [rbp+.LJ_STRING_LEN],12
 jne .Lwjn_object_unknown
 movabs rax,0x7361745f7473616c
 cmp [r15],rax
 jne .Lwjn_object_unknown
 cmp dword ptr [r15+8],0x64695f6b
 jne .Lwjn_object_unknown
 cmp qword ptr [rbp+.LJ_FOUND],0
 jne .Lwjn_object_duplicate
 call .Lwjn_json_colon
 test eax,eax
 jnz .Lwjn_parse_finish
 call .Lwjn_typed_u64
 test eax,eax
 jnz .Lwjn_parse_finish
 mov qword ptr [rbp+.LJ_FOUND],1
 jmp .Lwjn_object_next
.Lwjn_object_unknown:
 call .Lwjn_json_colon
 test eax,eax
 jnz .Lwjn_parse_finish
 call .Lwjn_json_ignore
 test eax,eax
 jnz .Lwjn_parse_finish
.Lwjn_object_next:
 call .Lwjn_json_ws
 cmp eax,125
 je .Lwjn_object_end
 cmp eax,-1
 je .Lwjn_object_eof
 cmp eax,44
 jne .Lwjn_object_bad_comma
 inc r14
 call .Lwjn_json_ws
 cmp eax,34
 je .Lwjn_object_key
 cmp eax,125
 je .Lwjn_object_trailing_comma
 cmp eax,-1
 je .Lwjn_top_eof
.Lwjn_object_bad_key:
 mov eax,.LJ_KEY
 call .Lwjn_json_error_peek
 jmp .Lwjn_parse_finish
.Lwjn_object_bad_comma:
 mov eax,.LJ_OBJECT_COMMA
 call .Lwjn_json_error_peek
 jmp .Lwjn_parse_finish
.Lwjn_object_trailing_comma:
 mov eax,.LJ_TRAILING_COMMA
 call .Lwjn_json_error_peek
 jmp .Lwjn_parse_finish
.Lwjn_object_eof:
 mov eax,.LJ_EOF_OBJECT
 call .Lwjn_json_error_peek
 jmp .Lwjn_parse_finish
.Lwjn_object_duplicate:
 /* deserialize_struct calls end_map even after a zero-position custom
  * visitor error. Its whitespace and optional closing brace affect fix_position. */
 call .Lwjn_json_ws
 cmp eax,125
 jne .Lwjn_duplicate_position
 inc r14
.Lwjn_duplicate_position:
 mov eax,.LJ_DUPLICATE
 call .Lwjn_json_error_current
 jmp .Lwjn_parse_finish
.Lwjn_object_end:
 inc r14
 cmp qword ptr [rbp+.LJ_FOUND],0
 jne .Lwjn_top_end
 mov eax,.LJ_MISSING
 call .Lwjn_json_error_current
 jmp .Lwjn_parse_finish
.Lwjn_top_end:
 call .Lwjn_json_ws
 cmp eax,-1
 je .Lwjn_parse_finish
 mov eax,.LJ_TRAILING
 call .Lwjn_json_error_peek

.Lwjn_parse_finish:
 mov rdi,[rbp+.LJ_OUT]
 movabs rax,0x3145544154534a57
 mov [rdi],rax
 xor eax,eax
 mov ecx,9
 add rdi,8
 rep stosq
 mov rdi,[rbp+.LJ_OUT]
 mov rbx,[rbp+.LJ_CODE]
 test rbx,rbx
 jnz .Lwjn_parse_failure
 mov rax,[rbp+.LJ_VALUE]
 mov [rdi+8],rax
 xor eax,eax
 jmp .Lwjn_parse_return
.Lwjn_parse_failure:
 mov r8,[rbp+.LJ_POS]
 mov ecx,1
 xor edx,edx
 xor esi,esi
.Lwjn_position_loop:
 cmp rsi,r8
 jae .Lwjn_position_done
 cmp byte ptr [r12+rsi],10
 je .Lwjn_position_newline
 inc rdx
 jmp .Lwjn_position_next
.Lwjn_position_newline:
 inc rcx
 xor edx,edx
.Lwjn_position_next:
 inc rsi
 jmp .Lwjn_position_loop
.Lwjn_position_done:
 mov [rdi+16],rcx
 mov [rdi+24],rdx
 mov eax,1
 cmp rbx,4
 ja .Lwjn_category_not_eof
 mov eax,3
.Lwjn_category_not_eof:
 cmp rbx,40
 jb .Lwjn_category_done
 mov eax,2
.Lwjn_category_done:
 mov [rdi+32],rax
 mov [rdi+40],rbx
 cmp rbx,.LJ_TYPE_STRUCT
 jb .Lwjn_error_status
 mov rax,[rbp+.LJ_KIND]
 mov [rdi+48],rax
 mov rax,[rbp+.LJ_BITS]
 mov [rdi+56],rax
 mov rax,[rbp+.LJ_BEGIN]
 mov [rdi+64],rax
 mov rax,[rbp+.LJ_END]
 mov [rdi+72],rax
.Lwjn_error_status:
 movabs rax,0x900000000
 or rax,rbx
.Lwjn_parse_return:
 add rsp,168
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbx
 pop rbp
 ret
.Lwjn_parse_abi:
 movabs rax,0x400000000
 ret
.size trnm_worker_state_parse_v1,.-trnm_worker_state_parse_v1

/* Peeking EOF returns -1, which is distinct from an actual NUL input byte. */
.Lwjn_json_peek:
 cmp r14,r13
 jae .Lwjn_peek_eof
 movzx eax,byte ptr [r12+r14]
 ret
.Lwjn_peek_eof:
 mov eax,-1
 ret
.Lwjn_json_ws:
 call .Lwjn_json_peek
 cmp eax,32
 je .Lwjn_ws_eat
 cmp eax,10
 je .Lwjn_ws_eat
 cmp eax,9
 je .Lwjn_ws_eat
 cmp eax,13
 jne .Lwjn_ws_done
.Lwjn_ws_eat:
 inc r14
 jmp .Lwjn_json_ws
.Lwjn_ws_done:
 ret
.Lwjn_json_error_current:
 mov [rbp+.LJ_CODE],rax
 mov [rbp+.LJ_POS],r14
 ret
.Lwjn_json_error_peek:
 mov [rbp+.LJ_CODE],rax
 mov rcx,r14
 cmp rcx,r13
 jae .Lwjn_error_peek_end
 inc rcx
.Lwjn_error_peek_end:
 mov [rbp+.LJ_POS],rcx
 ret
.Lwjn_json_colon:
 call .Lwjn_json_ws
 cmp eax,58
 je .Lwjn_colon_success
 cmp eax,-1
 mov eax,.LJ_COLON
 jne .Lwjn_json_error_peek
 mov eax,.LJ_EOF_OBJECT
 jmp .Lwjn_json_error_peek
.Lwjn_colon_success:
 inc r14
 xor eax,eax
 ret
/* rsi points to the required remaining literal, ecx is its byte count. */
.Lwjn_json_ident:
 xor edi,edi
.Lwjn_ident_loop:
 cmp edi,ecx
 jae .Lwjn_ident_ok
 cmp r14,r13
 jae .Lwjn_ident_eof
 movzx eax,byte ptr [r12+r14]
 inc r14
 cmp al,[rsi+rdi]
 jne .Lwjn_ident_bad
 inc edi
 jmp .Lwjn_ident_loop
.Lwjn_ident_ok:
 xor eax,eax
 ret
.Lwjn_ident_eof:
 mov eax,.LJ_EOF_VALUE
 jmp .Lwjn_json_error_current
.Lwjn_ident_bad:
 mov eax,.LJ_IDENTIFIER
 jmp .Lwjn_json_error_current

.Lwjn_typed_u64:
 call .Lwjn_json_ws
 cmp eax,-1
 je .Lwjn_typed_eof
 cmp eax,45
 je .Lwjn_typed_number
 cmp eax,48
 jb .Lwjn_typed_invalid
 cmp eax,57
 ja .Lwjn_typed_invalid
.Lwjn_typed_number:
 call .Lwjn_json_number
 test eax,eax
 jnz .Lwjn_typed_return
 cmp qword ptr [rbp+.LJ_KIND],3
 jne .Lwjn_typed_bad_number
 mov rax,[rbp+.LJ_BITS]
 mov [rbp+.LJ_VALUE],rax
 xor eax,eax
.Lwjn_typed_return:
 ret
.Lwjn_typed_bad_number:
 mov eax,.LJ_TYPE_U64
 cmp qword ptr [rbp+.LJ_KIND],4
 jne .Lwjn_json_error_current
 mov eax,.LJ_VALUE_U64
 jmp .Lwjn_json_error_current
.Lwjn_typed_invalid:
 mov edi,.LJ_TYPE_U64
 jmp .Lwjn_invalid_type
.Lwjn_typed_eof:
 mov eax,.LJ_EOF_VALUE
 jmp .Lwjn_json_error_peek

.Lwjn_invalid_type:
 mov [rbp+.LJ_EXPECTED],rdi
 mov [rbp+.LJ_BEGIN],r14
 call .Lwjn_json_peek
 cmp eax,110
 je .Lwjn_invalid_null
 cmp eax,116
 je .Lwjn_invalid_true
 cmp eax,102
 je .Lwjn_invalid_false
 cmp eax,45
 je .Lwjn_invalid_number
 cmp eax,48
 jb .Lwjn_invalid_nonnumber
 cmp eax,57
 jbe .Lwjn_invalid_number
.Lwjn_invalid_nonnumber:
 cmp eax,34
 je .Lwjn_invalid_string
 cmp eax,91
 je .Lwjn_invalid_sequence
 cmp eax,123
 je .Lwjn_invalid_map
 mov eax,.LJ_VALUE_START
 jmp .Lwjn_json_error_peek
.Lwjn_invalid_null:
 inc r14
 lea rsi,[rip+.Lwjn_literal_ull]
 mov ecx,3
 call .Lwjn_json_ident
 test eax,eax
 jnz .Lwjn_invalid_return
 mov qword ptr [rbp+.LJ_KIND],1
 mov qword ptr [rbp+.LJ_BITS],0
 jmp .Lwjn_invalid_consumed
.Lwjn_invalid_true:
 inc r14
 lea rsi,[rip+.Lwjn_literal_rue]
 mov ecx,3
 call .Lwjn_json_ident
 test eax,eax
 jnz .Lwjn_invalid_return
 mov qword ptr [rbp+.LJ_KIND],2
 mov qword ptr [rbp+.LJ_BITS],1
 jmp .Lwjn_invalid_consumed
.Lwjn_invalid_false:
 inc r14
 lea rsi,[rip+.Lwjn_literal_alse]
 mov ecx,4
 call .Lwjn_json_ident
 test eax,eax
 jnz .Lwjn_invalid_return
 mov qword ptr [rbp+.LJ_KIND],2
 mov qword ptr [rbp+.LJ_BITS],0
 jmp .Lwjn_invalid_consumed
.Lwjn_invalid_number:
 call .Lwjn_json_number
 test eax,eax
 jnz .Lwjn_invalid_return
 jmp .Lwjn_invalid_consumed
.Lwjn_invalid_string:
 inc r14
 mov edi,1
 call .Lwjn_json_string
 test eax,eax
 jnz .Lwjn_invalid_return
 mov qword ptr [rbp+.LJ_KIND],6
 mov rax,[rbp+.LJ_STRING_LEN]
 mov [rbp+.LJ_BITS],rax
 jmp .Lwjn_invalid_consumed
.Lwjn_invalid_sequence:
 mov qword ptr [rbp+.LJ_KIND],7
 jmp .Lwjn_invalid_container
.Lwjn_invalid_map:
 mov qword ptr [rbp+.LJ_KIND],8
.Lwjn_invalid_container:
 mov qword ptr [rbp+.LJ_BITS],0
 lea rax,[r14+1]
 mov [rbp+.LJ_END],rax
 mov rax,[rbp+.LJ_EXPECTED]
 jmp .Lwjn_json_error_current
.Lwjn_invalid_consumed:
 mov [rbp+.LJ_END],r14
 mov rax,[rbp+.LJ_EXPECTED]
 jmp .Lwjn_json_error_current
.Lwjn_invalid_return:
 ret

/* Complete default-feature ParserNumber conversion, including the original
 * u64 overflow truncation, signed -0, decimal/exponent overflow and POW10 path. */
.Lwjn_json_number:
 mov [rbp+.LJ_BEGIN],r14
 mov qword ptr [rbp+.LJ_POSITIVE],1
 call .Lwjn_json_peek
 cmp eax,45
 jne .Lwjn_number_first
 inc r14
 mov qword ptr [rbp+.LJ_POSITIVE],0
.Lwjn_number_first:
 cmp r14,r13
 jae .Lwjn_number_eof
 movzx eax,byte ptr [r12+r14]
 inc r14
 cmp eax,48
 je .Lwjn_number_zero
 cmp eax,49
 jb .Lwjn_number_bad_current
 cmp eax,57
 ja .Lwjn_number_bad_current
 sub eax,48
 mov r8,rax
.Lwjn_number_integer_loop:
 call .Lwjn_json_peek
 sub eax,48
 cmp eax,9
 ja .Lwjn_number_integer_end
 movabs rdx,1844674407370955161
 cmp r8,rdx
 ja .Lwjn_number_long
 jb .Lwjn_number_integer_digit
 cmp eax,5
 ja .Lwjn_number_long
.Lwjn_number_integer_digit:
 imul r8,r8,10
 add r8,rax
 inc r14
 jmp .Lwjn_number_integer_loop
.Lwjn_number_integer_end:
 mov [rbp+.LJ_SIGNIFICAND],r8
 mov qword ptr [rbp+.LJ_EXPONENT],0
 call .Lwjn_json_peek
 cmp eax,46
 je .Lwjn_number_decimal
 cmp eax,101
 je .Lwjn_number_exponent
 cmp eax,69
 je .Lwjn_number_exponent
 cmp qword ptr [rbp+.LJ_POSITIVE],0
 je .Lwjn_number_negative_integer
 mov qword ptr [rbp+.LJ_KIND],3
 mov [rbp+.LJ_BITS],r8
 jmp .Lwjn_number_success
.Lwjn_number_negative_integer:
 mov rax,r8
 neg rax
 test rax,rax
 jns .Lwjn_number_float
 mov qword ptr [rbp+.LJ_KIND],4
 mov [rbp+.LJ_BITS],rax
 jmp .Lwjn_number_success
.Lwjn_number_zero:
 xor r8d,r8d
 call .Lwjn_json_peek
 sub eax,48
 cmp eax,9
 jbe .Lwjn_number_bad_peek
 jmp .Lwjn_number_integer_end
.Lwjn_number_long:
 mov [rbp+.LJ_SIGNIFICAND],r8
 mov qword ptr [rbp+.LJ_EXPONENT],0
.Lwjn_number_long_loop:
 call .Lwjn_json_peek
 cmp eax,48
 jb .Lwjn_number_long_end
 cmp eax,57
 ja .Lwjn_number_long_end
 inc r14
 inc qword ptr [rbp+.LJ_EXPONENT]
 jmp .Lwjn_number_long_loop
.Lwjn_number_long_end:
 cmp eax,46
 je .Lwjn_number_decimal
 cmp eax,101
 je .Lwjn_number_exponent
 cmp eax,69
 je .Lwjn_number_exponent
 jmp .Lwjn_number_float

.Lwjn_number_decimal:
 inc r14
 xor r9d,r9d
 mov r8,[rbp+.LJ_SIGNIFICAND]
.Lwjn_decimal_loop:
 call .Lwjn_json_peek
 sub eax,48
 cmp eax,9
 ja .Lwjn_decimal_end
 movabs rdx,1844674407370955161
 cmp r8,rdx
 ja .Lwjn_decimal_overflow
 jb .Lwjn_decimal_digit
 cmp eax,5
 ja .Lwjn_decimal_overflow
.Lwjn_decimal_digit:
 imul r8,r8,10
 add r8,rax
 inc r14
 dec r9
 jmp .Lwjn_decimal_loop
.Lwjn_decimal_overflow:
 mov [rbp+.LJ_SIGNIFICAND],r8
 add [rbp+.LJ_EXPONENT],r9
.Lwjn_decimal_discard:
 call .Lwjn_json_peek
 cmp eax,48
 jb .Lwjn_decimal_tail
 cmp eax,57
 ja .Lwjn_decimal_tail
 inc r14
 jmp .Lwjn_decimal_discard
.Lwjn_decimal_end:
 test r9,r9
 jz .Lwjn_decimal_missing
 mov [rbp+.LJ_SIGNIFICAND],r8
 add [rbp+.LJ_EXPONENT],r9
 call .Lwjn_json_peek
.Lwjn_decimal_tail:
 cmp eax,101
 je .Lwjn_number_exponent
 cmp eax,69
 je .Lwjn_number_exponent
 jmp .Lwjn_number_float
.Lwjn_decimal_missing:
 call .Lwjn_json_peek
 cmp eax,-1
 je .Lwjn_number_eof_peek
 jmp .Lwjn_number_bad_peek

.Lwjn_number_exponent:
 inc r14
 mov qword ptr [rbp+.LJ_EXP_POSITIVE],1
 call .Lwjn_json_peek
 cmp eax,43
 je .Lwjn_exponent_sign
 cmp eax,45
 jne .Lwjn_exponent_first
 mov qword ptr [rbp+.LJ_EXP_POSITIVE],0
.Lwjn_exponent_sign:
 inc r14
.Lwjn_exponent_first:
 cmp r14,r13
 jae .Lwjn_number_eof
 movzx eax,byte ptr [r12+r14]
 inc r14
 sub eax,48
 cmp eax,9
 ja .Lwjn_number_bad_current
 mov r8,rax
.Lwjn_exponent_loop:
 call .Lwjn_json_peek
 sub eax,48
 cmp eax,9
 ja .Lwjn_exponent_end
 inc r14
 cmp r8,214748364
 ja .Lwjn_exponent_overflow
 jb .Lwjn_exponent_digit
 cmp eax,7
 ja .Lwjn_exponent_overflow
.Lwjn_exponent_digit:
 imul r8,r8,10
 add r8,rax
 jmp .Lwjn_exponent_loop
.Lwjn_exponent_end:
 cmp qword ptr [rbp+.LJ_EXP_POSITIVE],0
 jne .Lwjn_exponent_add
 neg r8
.Lwjn_exponent_add:
 add r8,[rbp+.LJ_EXPONENT]
 mov rdx,2147483647
 cmp r8,rdx
 cmovg r8,rdx
 mov rdx,-2147483648
 cmp r8,rdx
 cmovl r8,rdx
 mov [rbp+.LJ_EXPONENT],r8
 jmp .Lwjn_number_float
.Lwjn_exponent_overflow:
 cmp qword ptr [rbp+.LJ_SIGNIFICAND],0
 je .Lwjn_exponent_zero_tail
 cmp qword ptr [rbp+.LJ_EXP_POSITIVE],0
 jne .Lwjn_number_range
.Lwjn_exponent_zero_tail:
 call .Lwjn_json_peek
 sub eax,48
 cmp eax,9
 ja .Lwjn_exponent_zero
 inc r14
 jmp .Lwjn_exponent_zero_tail
.Lwjn_exponent_zero:
 pxor xmm0,xmm0
 jmp .Lwjn_float_signed

.Lwjn_number_float:
 mov r8,[rbp+.LJ_SIGNIFICAND]
 test r8,r8
 js .Lwjn_float_unsigned_high
 cvtsi2sd xmm0,r8
 jmp .Lwjn_float_scale
.Lwjn_float_unsigned_high:
 mov rax,r8
 and eax,1
 shr r8,1
 or r8,rax
 cvtsi2sd xmm0,r8
 addsd xmm0,xmm0
.Lwjn_float_scale:
 mov r8,[rbp+.LJ_EXPONENT]
 lea r9,[rip+.Lwjn_pow10]
.Lwjn_float_scale_loop:
 mov rax,r8
 test rax,rax
 jns .Lwjn_float_abs
 neg rax
.Lwjn_float_abs:
 cmp rax,308
 ja .Lwjn_float_scale_large
 movsd xmm1,[r9+rax*8]
 test r8,r8
 js .Lwjn_float_divide
 mulsd xmm0,xmm1
 movq rax,xmm0
 shr rax,52
 cmp eax,0x7ff
 je .Lwjn_number_range
 jmp .Lwjn_float_signed
.Lwjn_float_divide:
 divsd xmm0,xmm1
 jmp .Lwjn_float_signed
.Lwjn_float_scale_large:
 pxor xmm1,xmm1
 ucomisd xmm0,xmm1
 je .Lwjn_float_signed
 test r8,r8
 jns .Lwjn_number_range
 divsd xmm0,qword ptr [r9+308*8]
 add r8,308
 jmp .Lwjn_float_scale_loop
.Lwjn_float_signed:
 movq rax,xmm0
 cmp qword ptr [rbp+.LJ_POSITIVE],0
 jne .Lwjn_float_store
 btc rax,63
.Lwjn_float_store:
 mov qword ptr [rbp+.LJ_KIND],5
 mov [rbp+.LJ_BITS],rax
.Lwjn_number_success:
 mov [rbp+.LJ_END],r14
 xor eax,eax
 ret
.Lwjn_number_bad_current:
 mov eax,.LJ_NUMBER
 jmp .Lwjn_json_error_current
.Lwjn_number_bad_peek:
 mov eax,.LJ_NUMBER
 jmp .Lwjn_json_error_peek
.Lwjn_number_eof:
 mov eax,.LJ_EOF_VALUE
 jmp .Lwjn_json_error_current
.Lwjn_number_eof_peek:
 mov eax,.LJ_EOF_VALUE
 jmp .Lwjn_json_error_peek
.Lwjn_number_range:
 mov eax,.LJ_NUMBER_RANGE
 jmp .Lwjn_json_error_current

/* strict=1 decodes into scratch, then validates UTF8 only at the closing
 * quote. strict=0 follows ignore_str: no UTF8/surrogate validation, and a raw
 * control error occurs BEFORE consuming the offending byte. */
.Lwjn_json_string:
 mov [rbp+.LJ_STRING_MODE],rdi
 mov qword ptr [rbp+.LJ_STRING_LEN],0
.Lwjn_string_loop:
 cmp r14,r13
 jae .Lwjn_string_eof
 movzx edx,byte ptr [r12+r14]
 cmp edx,34
 je .Lwjn_string_end
 cmp edx,92
 je .Lwjn_string_escape
 cmp edx,32
 jb .Lwjn_string_control
 inc r14
 cmp qword ptr [rbp+.LJ_STRING_MODE],0
 je .Lwjn_string_loop
 mov rax,[rbp+.LJ_STRING_LEN]
 mov [r15+rax],dl
 inc qword ptr [rbp+.LJ_STRING_LEN]
 jmp .Lwjn_string_loop
.Lwjn_string_control:
 cmp qword ptr [rbp+.LJ_STRING_MODE],0
 je .Lwjn_string_control_position
 inc r14
.Lwjn_string_control_position:
 mov eax,.LJ_CONTROL
 jmp .Lwjn_json_error_current
.Lwjn_string_end:
 inc r14
 cmp qword ptr [rbp+.LJ_STRING_MODE],0
 je .Lwjn_string_ok
 call .Lwjn_string_utf8
 test eax,eax
 jz .Lwjn_string_ok
 mov eax,.LJ_UNICODE
 jmp .Lwjn_json_error_current
.Lwjn_string_ok:
 xor eax,eax
 ret
.Lwjn_string_escape:
 inc r14
 cmp r14,r13
 jae .Lwjn_string_eof
 movzx edx,byte ptr [r12+r14]
 inc r14
 cmp edx,34
 je .Lwjn_escape_emit
 cmp edx,92
 je .Lwjn_escape_emit
 cmp edx,47
 je .Lwjn_escape_emit
 cmp edx,98
 je .Lwjn_escape_b
 cmp edx,102
 je .Lwjn_escape_f
 cmp edx,110
 je .Lwjn_escape_n
 cmp edx,114
 je .Lwjn_escape_r
 cmp edx,116
 je .Lwjn_escape_t
 cmp edx,117
 je .Lwjn_escape_unicode
 mov eax,.LJ_ESCAPE
 jmp .Lwjn_json_error_current
.Lwjn_escape_b:
 mov edx,8
 jmp .Lwjn_escape_emit
.Lwjn_escape_f:
 mov edx,12
 jmp .Lwjn_escape_emit
.Lwjn_escape_n:
 mov edx,10
 jmp .Lwjn_escape_emit
.Lwjn_escape_r:
 mov edx,13
 jmp .Lwjn_escape_emit
.Lwjn_escape_t:
 mov edx,9
.Lwjn_escape_emit:
 cmp qword ptr [rbp+.LJ_STRING_MODE],0
 je .Lwjn_string_loop
 call .Lwjn_string_scalar
 jmp .Lwjn_string_loop
.Lwjn_escape_unicode:
 call .Lwjn_string_hex
 test eax,eax
 jnz .Lwjn_string_ret
 cmp qword ptr [rbp+.LJ_STRING_MODE],0
 je .Lwjn_string_loop
 cmp edx,0xdc00
 jb .Lwjn_unicode_not_low
 cmp edx,0xdfff
 jbe .Lwjn_unicode_lone
.Lwjn_unicode_not_low:
 cmp edx,0xd800
 jb .Lwjn_unicode_emit
 cmp edx,0xdbff
 ja .Lwjn_unicode_emit
 mov r9d,edx
 cmp r14,r13
 jae .Lwjn_string_eof
 movzx eax,byte ptr [r12+r14]
 inc r14
 cmp eax,92
 jne .Lwjn_unicode_end
 cmp r14,r13
 jae .Lwjn_string_eof
 movzx eax,byte ptr [r12+r14]
 inc r14
 cmp eax,117
 jne .Lwjn_unicode_end
 call .Lwjn_string_hex
 test eax,eax
 jnz .Lwjn_string_ret
 cmp edx,0xdc00
 jb .Lwjn_unicode_lone
 cmp edx,0xdfff
 ja .Lwjn_unicode_lone
 sub r9d,0xd800
 shl r9d,10
 sub edx,0xdc00
 or edx,r9d
 add edx,0x10000
.Lwjn_unicode_emit:
 call .Lwjn_string_scalar
 jmp .Lwjn_string_loop
.Lwjn_unicode_lone:
 mov eax,.LJ_SURROGATE
 jmp .Lwjn_json_error_current
.Lwjn_unicode_end:
 mov eax,.LJ_HEX_END
 jmp .Lwjn_json_error_current
.Lwjn_string_eof:
 mov eax,.LJ_EOF_STRING
 jmp .Lwjn_json_error_current
.Lwjn_string_ret:
 ret

/* Consume all four raw bytes before reporting a malformed hex digit. */
.Lwjn_string_hex:
 mov rax,r13
 sub rax,r14
 cmp rax,4
 jb .Lwjn_hex_eof
 mov rsi,r14
 add r14,4
 xor edx,edx
 xor ecx,ecx
.Lwjn_hex_loop:
 movzx eax,byte ptr [r12+rsi]
 inc rsi
 cmp eax,48
 jb .Lwjn_hex_bad
 cmp eax,57
 jbe .Lwjn_hex_decimal
 or eax,32
 sub eax,97
 cmp eax,5
 ja .Lwjn_hex_bad
 add eax,10
 jmp .Lwjn_hex_digit
.Lwjn_hex_decimal:
 sub eax,48
.Lwjn_hex_digit:
 shl edx,4
 or edx,eax
 inc ecx
 cmp ecx,4
 jb .Lwjn_hex_loop
 xor eax,eax
 ret
.Lwjn_hex_bad:
 mov eax,.LJ_ESCAPE
 jmp .Lwjn_json_error_current
.Lwjn_hex_eof:
 mov r14,r13
 jmp .Lwjn_string_eof

/* Append a validated scalar edx; the decoded form cannot exceed raw input. */
.Lwjn_string_scalar:
 mov rsi,[rbp+.LJ_STRING_LEN]
 cmp edx,0x80
 jb .Lwjn_scalar_one
 cmp edx,0x800
 jb .Lwjn_scalar_two
 cmp edx,0x10000
 jb .Lwjn_scalar_three
 mov eax,edx
 shr eax,18
 or eax,0xf0
 mov [r15+rsi],al
 inc rsi
 mov eax,edx
 shr eax,12
 and eax,63
 or eax,0x80
 mov [r15+rsi],al
 inc rsi
 jmp .Lwjn_scalar_penultimate
.Lwjn_scalar_three:
 mov eax,edx
 shr eax,12
 or eax,0xe0
 mov [r15+rsi],al
 inc rsi
 jmp .Lwjn_scalar_penultimate
.Lwjn_scalar_two:
 mov eax,edx
 shr eax,6
 or eax,0xc0
 mov [r15+rsi],al
 inc rsi
 jmp .Lwjn_scalar_last
.Lwjn_scalar_penultimate:
 mov eax,edx
 shr eax,6
 and eax,63
 or eax,0x80
 mov [r15+rsi],al
 inc rsi
.Lwjn_scalar_last:
 and edx,63
 or edx,0x80
.Lwjn_scalar_one:
 mov [r15+rsi],dl
 inc rsi
 mov [rbp+.LJ_STRING_LEN],rsi
 ret

.Lwjn_string_utf8:
 xor esi,esi
 mov rcx,[rbp+.LJ_STRING_LEN]
.Lwjn_utf8_loop:
 cmp rsi,rcx
 jae .Lwjn_utf8_ok
 movzx eax,byte ptr [r15+rsi]
 inc rsi
 cmp eax,0x80
 jb .Lwjn_utf8_loop
 cmp eax,0xc2
 jb .Lwjn_utf8_bad
 cmp eax,0xdf
 jbe .Lwjn_utf8_two
 cmp eax,0xef
 jbe .Lwjn_utf8_three
 cmp eax,0xf4
 ja .Lwjn_utf8_bad
 mov edx,3
 mov r8d,0x80
 mov r9d,0xbf
 cmp eax,0xf0
 jne .Lwjn_utf8_not_f0
 mov r8d,0x90
.Lwjn_utf8_not_f0:
 cmp eax,0xf4
 jne .Lwjn_utf8_tail
 mov r9d,0x8f
 jmp .Lwjn_utf8_tail
.Lwjn_utf8_three:
 mov edx,2
 mov r8d,0x80
 mov r9d,0xbf
 cmp eax,0xe0
 jne .Lwjn_utf8_not_e0
 mov r8d,0xa0
.Lwjn_utf8_not_e0:
 cmp eax,0xed
 jne .Lwjn_utf8_tail
 mov r9d,0x9f
 jmp .Lwjn_utf8_tail
.Lwjn_utf8_two:
 mov edx,1
 mov r8d,0x80
 mov r9d,0xbf
.Lwjn_utf8_tail:
 mov rax,rcx
 sub rax,rsi
 cmp rax,rdx
 jb .Lwjn_utf8_bad
 movzx eax,byte ptr [r15+rsi]
 cmp eax,r8d
 jb .Lwjn_utf8_bad
 cmp eax,r9d
 ja .Lwjn_utf8_bad
 inc rsi
 dec edx
.Lwjn_utf8_rest:
 test edx,edx
 jz .Lwjn_utf8_loop
 movzx eax,byte ptr [r15+rsi]
 and eax,0xc0
 cmp eax,0x80
 jne .Lwjn_utf8_bad
 inc rsi
 dec edx
 jmp .Lwjn_utf8_rest
.Lwjn_utf8_bad:
 mov eax,1
 ret
.Lwjn_utf8_ok:
 xor eax,eax
 ret

/* IgnoredAny's numbers validate syntax only, with intentionally different
 * EOF errors from the typed ParserNumber path and no exponent range check. */
.Lwjn_ignore_number:
 call .Lwjn_json_peek
 cmp eax,45
 jne .Lwjn_ignore_number_first
 inc r14
.Lwjn_ignore_number_first:
 cmp r14,r13
 jae .Lwjn_number_bad_current
 movzx eax,byte ptr [r12+r14]
 inc r14
 cmp eax,48
 je .Lwjn_ignore_number_zero
 cmp eax,49
 jb .Lwjn_number_bad_current
 cmp eax,57
 ja .Lwjn_number_bad_current
.Lwjn_ignore_integer_loop:
 call .Lwjn_json_peek
 cmp eax,48
 jb .Lwjn_ignore_number_tail
 cmp eax,57
 ja .Lwjn_ignore_number_tail
 inc r14
 jmp .Lwjn_ignore_integer_loop
.Lwjn_ignore_number_zero:
 call .Lwjn_json_peek
 cmp eax,48
 jb .Lwjn_ignore_number_tail
 cmp eax,57
 jbe .Lwjn_number_bad_peek
.Lwjn_ignore_number_tail:
 cmp eax,46
 je .Lwjn_ignore_decimal
 cmp eax,101
 je .Lwjn_ignore_exponent
 cmp eax,69
 je .Lwjn_ignore_exponent
 xor eax,eax
 ret
.Lwjn_ignore_decimal:
 inc r14
 xor r8d,r8d
.Lwjn_ignore_decimal_loop:
 call .Lwjn_json_peek
 cmp eax,48
 jb .Lwjn_ignore_decimal_end
 cmp eax,57
 ja .Lwjn_ignore_decimal_end
 inc r14
 mov r8d,1
 jmp .Lwjn_ignore_decimal_loop
.Lwjn_ignore_decimal_end:
 test r8d,r8d
 jz .Lwjn_number_bad_peek
 cmp eax,101
 je .Lwjn_ignore_exponent
 cmp eax,69
 je .Lwjn_ignore_exponent
 xor eax,eax
 ret
.Lwjn_ignore_exponent:
 inc r14
 call .Lwjn_json_peek
 cmp eax,43
 je .Lwjn_ignore_exponent_sign
 cmp eax,45
 jne .Lwjn_ignore_exponent_first
.Lwjn_ignore_exponent_sign:
 inc r14
.Lwjn_ignore_exponent_first:
 cmp r14,r13
 jae .Lwjn_number_bad_current
 movzx eax,byte ptr [r12+r14]
 inc r14
 sub eax,48
 cmp eax,9
 ja .Lwjn_number_bad_current
.Lwjn_ignore_exponent_loop:
 call .Lwjn_json_peek
 sub eax,48
 cmp eax,9
 ja .Lwjn_ignore_number_done
 inc r14
 jmp .Lwjn_ignore_exponent_loop
.Lwjn_ignore_number_done:
 xor eax,eax
 ret

/* Iterative frame stack exactly mirrors ignore_value's enclosing/scratch
 * states. No recursion counter is introduced for unknown-field containers. */
.Lwjn_json_ignore:
 mov qword ptr [rbp+.LJ_DEPTH],0
 mov qword ptr [rbp+.LJ_ENCLOSING],0
.Lwjn_ignore_value:
 call .Lwjn_json_ws
 cmp eax,-1
 je .Lwjn_ignore_value_eof
 cmp eax,110
 je .Lwjn_ignore_null
 cmp eax,116
 je .Lwjn_ignore_true
 cmp eax,102
 je .Lwjn_ignore_false
 cmp eax,45
 je .Lwjn_ignore_numeric
 cmp eax,48
 jb .Lwjn_ignore_not_number
 cmp eax,57
 jbe .Lwjn_ignore_numeric
.Lwjn_ignore_not_number:
 cmp eax,34
 je .Lwjn_ignore_string
 cmp eax,91
 je .Lwjn_ignore_new_frame
 cmp eax,123
 je .Lwjn_ignore_new_frame
 mov eax,.LJ_VALUE_START
 jmp .Lwjn_json_error_peek
.Lwjn_ignore_value_eof:
 mov eax,.LJ_EOF_VALUE
 jmp .Lwjn_json_error_peek
.Lwjn_ignore_null:
 inc r14
 lea rsi,[rip+.Lwjn_literal_ull]
 mov ecx,3
 call .Lwjn_json_ident
 jmp .Lwjn_ignore_scalar_done
.Lwjn_ignore_true:
 inc r14
 lea rsi,[rip+.Lwjn_literal_rue]
 mov ecx,3
 call .Lwjn_json_ident
 jmp .Lwjn_ignore_scalar_done
.Lwjn_ignore_false:
 inc r14
 lea rsi,[rip+.Lwjn_literal_alse]
 mov ecx,4
 call .Lwjn_json_ident
 jmp .Lwjn_ignore_scalar_done
.Lwjn_ignore_numeric:
 call .Lwjn_ignore_number
 jmp .Lwjn_ignore_scalar_done
.Lwjn_ignore_string:
 inc r14
 xor edi,edi
 call .Lwjn_json_string
.Lwjn_ignore_scalar_done:
 test eax,eax
 jnz .Lwjn_ignore_ret
 mov rbx,[rbp+.LJ_ENCLOSING]
 mov qword ptr [rbp+.LJ_ENCLOSING],0
 test rbx,rbx
 jnz .Lwjn_ignore_accept
 cmp qword ptr [rbp+.LJ_DEPTH],0
 je .Lwjn_ignore_done
 dec qword ptr [rbp+.LJ_DEPTH]
 mov rcx,[rbp+.LJ_DEPTH]
 movzx ebx,byte ptr [r15+rcx]
.Lwjn_ignore_accept:
 mov r10d,1
 jmp .Lwjn_ignore_inner
.Lwjn_ignore_new_frame:
 mov ebx,eax
 mov rax,[rbp+.LJ_ENCLOSING]
 test rax,rax
 jz .Lwjn_ignore_new_ready
 mov rcx,[rbp+.LJ_DEPTH]
 mov [r15+rcx],al
 inc qword ptr [rbp+.LJ_DEPTH]
 mov qword ptr [rbp+.LJ_ENCLOSING],0
.Lwjn_ignore_new_ready:
 inc r14
 xor r10d,r10d
.Lwjn_ignore_inner:
 call .Lwjn_json_ws
 cmp eax,-1
 je .Lwjn_ignore_frame_eof
 cmp eax,44
 jne .Lwjn_ignore_not_comma
 test r10d,r10d
 jz .Lwjn_ignore_frame_content
 inc r14
 jmp .Lwjn_ignore_frame_content
.Lwjn_ignore_not_comma:
 cmp eax,93
 jne .Lwjn_ignore_not_close_list
 cmp ebx,91
 je .Lwjn_ignore_close
.Lwjn_ignore_not_close_list:
 cmp eax,125
 jne .Lwjn_ignore_not_close_map
 cmp ebx,123
 je .Lwjn_ignore_close
.Lwjn_ignore_not_close_map:
 test r10d,r10d
 jz .Lwjn_ignore_frame_content
 mov eax,.LJ_LIST_COMMA
 cmp ebx,91
 je .Lwjn_json_error_peek
 mov eax,.LJ_OBJECT_COMMA
 jmp .Lwjn_json_error_peek
.Lwjn_ignore_frame_eof:
 mov eax,.LJ_EOF_LIST
 cmp ebx,91
 je .Lwjn_json_error_peek
 mov eax,.LJ_EOF_OBJECT
 jmp .Lwjn_json_error_peek
.Lwjn_ignore_close:
 inc r14
 cmp qword ptr [rbp+.LJ_DEPTH],0
 je .Lwjn_ignore_done
 dec qword ptr [rbp+.LJ_DEPTH]
 mov rcx,[rbp+.LJ_DEPTH]
 movzx ebx,byte ptr [r15+rcx]
 mov r10d,1
 jmp .Lwjn_ignore_inner
.Lwjn_ignore_frame_content:
 mov [rbp+.LJ_ENCLOSING],rbx
 cmp ebx,123
 jne .Lwjn_ignore_value
 call .Lwjn_json_ws
 cmp eax,34
 je .Lwjn_ignore_key
 cmp eax,-1
 mov eax,.LJ_KEY
 jne .Lwjn_json_error_peek
 mov eax,.LJ_EOF_OBJECT
 jmp .Lwjn_json_error_peek
.Lwjn_ignore_key:
 inc r14
 xor edi,edi
 call .Lwjn_json_string
 test eax,eax
 jnz .Lwjn_ignore_ret
 call .Lwjn_json_colon
 test eax,eax
 jnz .Lwjn_ignore_ret
 jmp .Lwjn_ignore_value
.Lwjn_ignore_done:
 xor eax,eax
.Lwjn_ignore_ret:
 ret

.section .rodata
.Lwjn_literal_ull: .ascii "ull"
.Lwjn_literal_rue: .ascii "rue"
.Lwjn_literal_alse: .ascii "alse"
.p2align 3
.Lwjn_pow10:
.include "pow10_linux_x64.S"
.section .note.GNU-stack,"",@progbits
