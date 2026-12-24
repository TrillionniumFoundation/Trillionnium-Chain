
/home/qq/chain-hia-c9ac-lib-abi-inspection-r1/payload_digest.o:     file format elf64-x86-64


Disassembly of section .text:

0000000000000000 <trnm_worker_payload_digest_hia_v1>:
       0:	55                   	push   %rbp
       1:	48 89 e5             	mov    %rsp,%rbp
       4:	48 83 ec 40          	sub    $0x40,%rsp
       8:	48 89 bd c0 ff ff ff 	mov    %rdi,-0x40(%rbp)
       f:	48 89 b5 c8 ff ff ff 	mov    %rsi,-0x38(%rbp)
      16:	48 89 95 d0 ff ff ff 	mov    %rdx,-0x30(%rbp)
      1d:	48 89 8d d8 ff ff ff 	mov    %rcx,-0x28(%rbp)
      24:	4c 89 85 e0 ff ff ff 	mov    %r8,-0x20(%rbp)
      2b:	4c 89 8d e8 ff ff ff 	mov    %r9,-0x18(%rbp)
      32:	48 8d bd c0 ff ff ff 	lea    -0x40(%rbp),%rdi
      39:	48 8d b5 f8 ff ff ff 	lea    -0x8(%rbp),%rsi
      40:	e8 09 00 00 00       	call   4e <trnm_worker_payload_digest_hia_v1+0x4e>
      45:	48 8b 85 f8 ff ff ff 	mov    -0x8(%rbp),%rax
      4c:	c9                   	leave
      4d:	c3                   	ret
