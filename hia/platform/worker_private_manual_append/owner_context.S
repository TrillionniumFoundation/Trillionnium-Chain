/* Reviewed Linux x86-64 OS/ABI boundary, NOT genuine business HIA.
 * One static process-local mutex shared by every adapter in this owner image.
 * 0=unlocked,1=locked,2=contended, Linux PRIVATE futex wait/wake.
 * This reproduces ordinary Rust Mutex ownership; panic/poison/unwind equivalence
 * is not claimed. Never link a second context for automatic submission.
 */
.section .text
.globl trnm_worker_private_owner_context_v1
.type trnm_worker_private_owner_context_v1,@function
trnm_worker_private_owner_context_v1:
 lea rax,[rip+wpm_context]
 ret
.size trnm_worker_private_owner_context_v1,.-trnm_worker_private_owner_context_v1

.hidden wpm_context_acquire
.globl wpm_context_acquire
.type wpm_context_acquire,@function
wpm_context_acquire:
 push rbx
 mov rbx,rdi
 xor eax,eax
 mov edx,1
 lock cmpxchg dword ptr [rbx+16],edx
 jz wpm_mutex_acquired
wpm_mutex_spin_start:
 mov ecx,100
wpm_mutex_spin:
 mov eax,dword ptr [rbx+16]
 cmp eax,1
 jne wpm_mutex_observed
 pause
 dec ecx
 jnz wpm_mutex_spin
wpm_mutex_observed:
 cmp eax,2
 je wpm_mutex_wait
 mov eax,2
 xchg dword ptr [rbx+16],eax
 test eax,eax
 jz wpm_mutex_acquired
wpm_mutex_wait:
 lea rdi,[rbx+16]
 mov esi,128
 mov edx,2
 xor r10d,r10d
 xor r8d,r8d
 xor r9d,r9d
 mov eax,202
 syscall
 jmp wpm_mutex_spin_start
wpm_mutex_acquired:
 xor eax,eax
 pop rbx
 ret
.size wpm_context_acquire,.-wpm_context_acquire

.hidden wpm_context_release
.globl wpm_context_release
.type wpm_context_release,@function
wpm_context_release:
 xor eax,eax
 xchg dword ptr [rdi+16],eax
 cmp eax,2
 jne wpm_mutex_released
 add rdi,16
 mov esi,129
 mov edx,1
 xor r10d,r10d
 xor r8d,r8d
 xor r9d,r9d
 mov eax,202
 syscall
wpm_mutex_released:
 xor eax,eax
 ret
.size wpm_context_release,.-wpm_context_release

.section .data
.balign 64
.hidden wpm_context
.globl wpm_context
.type wpm_context,@object
wpm_context:
 .quad 0x3158544352505754,1
 .long 0,0
 .zero 40
.size wpm_context,.-wpm_context
.section .text
