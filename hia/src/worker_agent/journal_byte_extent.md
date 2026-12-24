# Worker journal byte extent candidate

Exact append and encode checked length addition, separator byte and 64 MiB guard. Native input is two complete little-endian u64 lengths on x86_64 GNU Linux; output status 0 fits, 1 arithmetic overflow (including separator), 2 byte capacity, 3 malformed input. All buffers unchanged. Rust owns JSON input, record count, reads, locks, synchronization, mutation, exact error ordering. No default selection or cross-platform claim.
