/* Called only from the original flags-zero pidfd_open site.
 * Entry rsp % 16 == 8; selected SysV callback entry has the same alignment.
 * Preserve the syscall-preserved integer registers at this fixed call site.
 * The original continuation recomputes flags with test rax,rax and has no
 * live vector-register input. RAX carries the exact returned descriptor or
 * negative errno; RCX/R11 remain syscall-clobbered.
 * Slot +2496 is fixed before the containing prefix becomes RX.
 */
.intel_syntax noprefix
.text
.globl subreaper_selected_pidfd_bridge
subreaper_selected_pidfd_bridge:
.Lbridge:
    mov r11,qword ptr [rip+.Lcallback]
    test r11,r11
    jnz .Lselected
    mov eax,434
    syscall
    ret
.Lselected:
    push rdi
    push rsi
    push rdx
    push r8
    push r9
    push r10
    sub rsp,8
    call r11
    add rsp,8
    pop r10
    pop r9
    pop r8
    pop rdx
    pop rsi
    pop rdi
    ret
.set .Lcallback,.Lbridge+2496-2560
.section .note.GNU-stack,"",@progbits
