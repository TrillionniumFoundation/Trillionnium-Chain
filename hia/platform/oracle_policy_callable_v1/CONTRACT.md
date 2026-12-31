# Oracle policy scalar callable

The Linux x86-64 System V entry `trnm_oracle_policy_validate_v1` takes minimum, staleness, deviation and rate as four unsigned 64-bit words. Minimum, deviation and rate must fit their original u32 fields; foreign words outside those domains return 100. Staleness retains all 64 bits.

| Status | Original check, in execution order |
| --- | --- |
| 1 | Minimum source count is zero |
| 2 | Maximum staleness is zero |
| 3 | Maximum deviation exceeds 10,000 basis points |
| 4 | Maximum update rate is zero |
| 5 | Minimum source count exceeds maximum update rate |
| 0 | All checks accept |

The original 2,522-byte HIA entry has no pointers, imports or host policy fallback. The fixed selfhost compiler SHA-256 is `87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`. The producer checks actual ELF bytes, symbol identity, absence of imports and relocations, complete deterministic archive and source intervals.

The retained 17-test fixture executes six original business methods on each side, full-width boundaries, all staleness bits, ordered failures and foreign-domain refusals. Two deliberately wrong providers must fail. Ordinary Cargo selection requires its separate consumer qualification.
