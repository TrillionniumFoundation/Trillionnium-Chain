/* New ordinary-call return bridge. No unwind crosses a native frame.
 * rax is the actual successful-directory close failure.
 * The original shared Once and its completed cache remain unchanged.
 */
.intel_syntax noprefix
.text
.globl trnm_subreaper_directory_unwind_return
trnm_subreaper_directory_unwind_return:
    neg eax
    mov [r12+768+20],eax
    mov dword ptr [r12+768+12],1
    mov dword ptr [r12+768+16],9
    mov dword ptr [r12+768+84],1
    ret
