# V21 test observer: reviewed GCC 13 machine profile

The exact-source public run [49707619594](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/49707619594), at producer `b2f1a3cbc9fa10c843239175f0d11c17fd96bcf5`, passed native core execution and the selfhost plain physical prepare profile. Its observed build then stopped at the frozen V7 observer reader. This was an admission failure, not a successful observed qualification.

The retained artifact is `16957423895`. The ZIP is 80,282,288 bytes, SHA256 `bce66b1bd7d5ef1abb6f124c020e49e42cc9e2677178cf8c10f0464ea5b773df`; its evidence tar SHA256 is `b38b6726fbeb91bc310b9757e0fa69573296066a3230f160eb9ea9b5e8d991f3`. The actual platform command compiled the unchanged `generation_sqlite_owner_v3/observer.c` with `/usr/bin/x86_64-linux-gnu-gcc-13`, C17, `-O2 -Wall -Wextra -Werror -fPIC -fvisibility=hidden -fno-strict-aliasing -fno-ident`. The provider receipt identifies that compiler as 1,023,032 bytes, SHA256 `1b99826121ae6682a634e5efe09bd3e3df58ce58e0b28f849114ab5b89139c26`.

The source contains only the existing test trace/gate/kill hook. No production carrier, HIA unit, protocol, signed data, original source, compiler default or hardening option changes in this fix. The new adapter belongs only to V21. V7 remains byte-for-byte frozen.

## Complete retained object

The actual ELF object is 3,080 bytes, SHA256 `8053cad5d4df89bf54b6ca2340dbdbbbc1400aa856e8897053e5e00213aa905f`. The hex fixture preserves every byte for review and negative checks. It is test data and is never substituted for a newly compiled observer in the qualifier.

Its only executable section contains 597 bytes, SHA256 `90f54de2f1e9f145848f0198d3565d16fc2af576a9f4b7553ebd2f2a75f87087`. There are exactly two functions: local `option` at 0, length 121, and hidden global `trnm_generation_owner_v3_observe` at 128, length 469. The public entry retains ENDBR64. V7's separately reviewed 607-byte GCC 15 profile and its existing original-import profile continue through the unchanged V7 checker.

All 21 text relocations are bounded, disjoint, and have the original `-4` addend. Six are RIP-relative reads of the complete original option strings. Fifteen are PLT calls; their entire import set is `getenv`, `strtoul`, `kill`, `getpid`, `_exit`, `read`, `write`, `__errno_location`, and `__stack_chk_fail`. No writable static state, additional executable section, new environment option or foreign effect is admitted. The frozen ELF reader still checks these properties and the unwind relocations.

## Reviewed control flow

`option` reads the named environment string. Absent or empty values return zero. Decimal conversion retains the end-pointer check and the 65535 maximum; invalid values call `_exit(120)`. Its only normal return passes the actual FS:0x28 canary comparison.

The observation entry assembles exactly eight response bytes as a little-endian status and retains the five original 64-bit trace words on its stack. A configured trace descriptor writes exactly forty bytes, with the original partial-write and EINTR loop; other failures call `_exit(121)`. The gate uses the same action/phase predicates, reads exactly one byte with EINTR retry, and requires `G`, otherwise `_exit(122)`. The original kill predicates call `kill(getpid(), SIGKILL)` and retain `_exit(123)` / `_exit(124)`. The response and request remain read-only to this hook. The complete 597-byte digest binds every branch, register choice, immediate, loop and padding byte, including code outside the canary paths.

| Function | Canary load | Stack save | Stack slot | Restore | FS comparison | JNE | Failure call |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| option | 0x04 | 0x0d | 8 | 0x28 | 0x2d | 0x36 | 0x74 |
| observe | 0x9b | 0xa4 | 56 | 0x125 | 0x12a | 0x133 | 0x250 |

Both mismatch branches are decoded and must target the real guard calls, whose relocations are exactly at 0x75 and 0x251. The adapter independently verifies the canary load/save/restore/compare instruction bytes. It does not merely allow an extra import.

## Linked image and regression checks

The linked reader checks every foreign call through its actual PLT/GOT target, all six read-only option strings, and complete machine text after normalizing only the exact validated relocations. It does not trust a linker return code or an observer-reported status.

The focused test accepts the retained actual object and a genuinely linked image; verifies the old reader still rejects this new profile; rejects a mutation at each of the 597 machine-text bytes; rejects all six altered option names; rejects either canary failure relocation retargeted to `_exit`; and rejects six linked-text changes spanning entry, canary and failure paths. The normal qualifier still freshly compiles its observer, checks the linked object, and executes all four plain/observed native profiles. This fixture test is not a substitute for that public CI execution.
